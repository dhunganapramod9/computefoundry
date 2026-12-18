# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["iapws==1.5.4", "numpy==2.5.5", "scipy==1.18.1"]
# ///
"""External physics and integer optimization checks for the two bundled examples.

No ComputeFoundry imports. Read artifacts produced by the installed engine.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from iapws import IAPWS97
from scipy.optimize import Bounds, LinearConstraint, milp


def water(campus: dict) -> list[dict]:
    result = campus["result"]
    d = next(x for x in result["designs"] if x["id"] == campus["selected"])
    thermal = d["thermal"]
    if not thermal["liquid_kw"]:
        raise ValueError("Liquid-cooled design required")
    rows = []
    for inlet in (15, 25, 35):
        cold = IAPWS97(T=273.15 + inlet, P=0.2)
        hot = IAPWS97(T=273.15 + inlet + result["inputs"]["delta_c"], P=0.2)
        ref = thermal["liquid_kw"] / (hot.h - cold.h)
        rows.append(
            dict(
                inlet_c=inlet,
                pressure_mpa=0.2,
                reference_kg_s=ref,
                model_kg_s=thermal["flow_kg_s"],
                error_percent=100 * (thermal["flow_kg_s"] / ref - 1),
            )
        )
    return rows


def capacity(texas: dict) -> dict:
    if (
        texas["result"]["hash"]
        != "166cb5d0087552be6013846b67d3efd2e2a4763ac0976f54a0487c4580a92c95"
    ):
        raise ValueError("Fixed reference requires the unmodified Texas example")
    # Fixed Texas test vector in kW and millions of USD.
    # Integer variables: full racks, leaves, transformers, UPS, generators, chillers.
    # Relax site geometry entirely. The MILP maximum is an upper bound.
    r, leaves, t, u, g, c = np.eye(6)
    it = 40.8 * r + 1.716 * leaves
    fixed = 1200 + 4 * 1.716
    grid = 1.25 * it
    # N+1. Reserve one installed unit in each bank.
    constraints = [
        (r - 32 * leaves, 0),
        (grid, 80000 - 1.25 * fixed),
        (it, 100000 - fixed),
        (grid - 2375 * t, -2375 - 1.25 * fixed),
        (it - 1140 * u, -1140 - fixed),
        (grid - 3000 * g, -3000 - 1.25 * fixed),
        (it - 1600 * c, -1600 - fixed),
        (r + 0.03 * leaves + 0.016 * it, 3000 - 50 - 3.24 - 4 * 0.03 - 0.016 * fixed),
    ]
    matrix, upper = zip(*constraints, strict=True)
    result = milp(
        -r,
        integrality=np.ones(6),
        bounds=Bounds(
            [1440, 1, 1, 1, 1, 1], [2048, 64, np.inf, np.inf, np.inf, np.inf]
        ),
        constraints=LinearConstraint(matrix, -np.inf, upper),
        options={"mip_rel_gap": 0},
    )
    if not result.success:
        raise RuntimeError(result.message)
    winner = max(texas["result"]["designs"], key=lambda x: x["gpus"])
    return dict(
        highs_rack_bound=round(-result.fun),
        engine_racks=winner["racks"],
        engine_gpus=winner["gpus"],
        gap=result.mip_gap,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("campus", type=Path)
    parser.add_argument("texas", type=Path)
    args = parser.parse_args()
    flow = water(json.loads(args.campus.read_text()))
    bound = capacity(json.loads(args.texas.read_text()))
    print(json.dumps(dict(water=flow, capacity=bound), indent=2))
    if (
        max(abs(row["error_percent"]) for row in flow) > 0.5
        or bound["highs_rack_bound"] != bound["engine_racks"]
        or bound["engine_gpus"] != 32 * bound["engine_racks"]
    ):
        raise SystemExit("Reference check failed")
