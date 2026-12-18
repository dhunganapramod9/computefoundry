"""Compare the radial sweep with a dense nodal Newton solve on MATPOWER case33bw."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from foundry.powerflow import sweep


def compare(path: Path) -> dict:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != "b40831eeb444669ae876e2996f0dda9f05cd83e81b314b8dfca51e4890cca95d":
        raise ValueError("Unexpected case33bw revision")

    def matrix(name):
        body = raw.decode().split(f"mpc.{name} = [")[1].split("];")[0]
        return np.array(
            [
                list(map(float, row.strip().rstrip(";").split()))
                for row in body.splitlines()[1:]
                if row.strip()
            ]
        )

    buses = matrix("bus")
    lines = sorted((row for row in matrix("branch") if row[10]), key=lambda row: row[1])
    assert [int(row[1]) for row in lines] == list(range(2, 34))
    loads = buses[1:, 2] + 1j * buses[1:, 3]
    kv = buses[0, 9]
    result = sweep(
        kv,
        [int(row[0]) - 1 for row in lines],
        [complex(*row[2:4]) for row in lines],
        loads.tolist(),
    )
    # Independent bus admittance formulation in per unit on a 1 MVA base.
    y = np.zeros((33, 33), complex)
    for row in lines:
        i, j = int(row[0]) - 1, int(row[1]) - 1
        a = kv**2 / complex(*row[2:4])
        y[i, i] += a
        y[j, j] += a
        y[i, j] -= a
        y[j, i] -= a

    def voltages(x):
        return np.r_[1, x[:32] + 1j * x[32:]]

    def residual(x):
        v = voltages(x)
        mismatch = (v * np.conj(y @ v))[1:] + loads / 1000
        return np.r_[mismatch.real, mismatch.imag]

    x = np.r_[np.ones(32), np.zeros(32)]
    for _ in range(12):
        if max(abs(residual(x))) < 1e-12:
            break
        dx = 1e-5
        jac = np.column_stack(
            [(residual(x + h) - residual(x - h)) / (2 * dx) for h in np.eye(64) * dx]
        )
        x -= np.linalg.solve(jac, residual(x))
    v = voltages(x)
    losses = (v * np.conj(y @ v)).sum().real * 1000
    computed = np.array(
        [
            b["voltage_pu"] * np.exp(1j * np.deg2rad(b["angle_deg"]))
            for b in result["buses"]
        ]
    )
    error = max(abs(computed - v[1:]))
    if (
        max(abs(residual(x))) > 1e-11
        or error > 1e-8
        or abs(losses - result["loss_kw"]) > 1e-5
    ):
        raise ArithmeticError("Cross-check failed")
    return dict(
        sha256=digest,
        weakest_bus=int(np.argmin(abs(v))) + 1,
        minimum_pu=min(abs(v)),
        newton_loss_kw=losses,
        sweep_loss_kw=result["loss_kw"],
        max_phasor_error_pu=error,
        sweep_iterations=result["iterations"],
    )


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
