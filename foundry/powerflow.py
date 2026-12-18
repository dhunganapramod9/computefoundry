"""Balanced radial AC current summation in per-phase SI units."""

from cmath import phase
from math import degrees, fsum, sqrt

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Branch(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, frozen=True
    )
    bus: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
    parent: str
    r_ohm: float = Field(ge=0, le=1000)
    x_ohm: float = Field(ge=0, le=1000)
    ampacity_a: float = Field(gt=0, le=1e6)
    load_share: float = Field(ge=0, le=1)


class Feeder(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, frozen=True
    )
    line_kv: float = Field(ge=0.1, le=500)
    power_factor: float = Field(ge=0.1, le=1)
    min_pu: float = Field(gt=0, le=1)
    branches: list[Branch] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def topology(self):
        seen = {"source"}
        for b in self.branches:
            if b.bus in seen or b.parent not in seen:
                raise ValueError(
                    "Unique buses must follow their parents, starting at source"
                )
            seen.add(b.bus)
        if abs(fsum(b.load_share for b in self.branches) - 1) > 1e-10:
            raise ValueError("Feeder load shares must sum to one")
        return self


def sweep(
    line_kv: float,
    parents: list[int],
    impedance: list[complex],
    loads_kva: list[complex],
    limit: int = 100,
) -> dict:
    """Bus zero is the slack. Branch i ends at bus i+1. PQ is three-phase."""
    if (
        not (len(parents) == len(impedance) == len(loads_kva))
        or any(p < 0 or p > i for i, p in enumerate(parents))
        or line_kv <= 0
    ):
        raise ValueError("Invalid radial network")
    base = line_kv * 1000 / sqrt(3)
    voltage = [complex(base)] * (len(parents) + 1)
    for iteration in range(1, limit + 1):
        if min(map(abs, voltage)) < base * 1e-8:
            break
        current = [0j] + [
            (s * 1000 / 3 / v).conjugate()
            for s, v in zip(loads_kva, voltage[1:], strict=True)
        ]
        for i in range(len(parents), 0, -1):
            current[parents[i - 1]] += current[i]
        updated = [complex(base)]
        for i, p in enumerate(parents):
            updated.append(updated[p] - impedance[i] * current[i + 1])
        error = max(abs(x - y) / base for x, y in zip(voltage, updated, strict=True))
        voltage = updated
        if error < 1e-10:
            loss = [
                3 * abs(a) ** 2 * z / 1000
                for a, z in zip(current[1:], impedance, strict=True)
            ]
            source = 3 * base * current[0].conjugate() / 1000
            return dict(
                converged=True,
                iterations=iteration,
                residual_pu=error,
                source_kw=source.real,
                source_kvar=source.imag,
                loss_kw=sum(loss).real,
                loss_kvar=sum(loss).imag,
                balance_error_kva=abs(source - sum(loads_kva) - sum(loss)),
                buses=[
                    dict(
                        voltage_pu=abs(v) / base,
                        angle_deg=degrees(phase(v)),
                        current_a=abs(a),
                        loss_kw=loss_item.real,
                    )
                    for v, a, loss_item in zip(
                        voltage[1:], current[1:], loss, strict=True
                    )
                ],
            )
    return dict(converged=False, iterations=iteration if limit > 0 else 0)


def load_flow(feeder: Feeder, it_kw: float, loss_budget_kw: float) -> dict:
    index = {"source": 0}
    index.update({b.bus: i + 1 for i, b in enumerate(feeder.branches)})
    q = it_kw * sqrt(1 / feeder.power_factor**2 - 1)
    result = sweep(
        feeder.line_kv,
        [index[b.parent] for b in feeder.branches],
        [complex(b.r_ohm, b.x_ohm) for b in feeder.branches],
        [complex(it_kw, q) * b.load_share for b in feeder.branches],
    )
    if not result["converged"]:
        return result
    violations = []
    for b, row in zip(feeder.branches, result["buses"], strict=True):
        row.update(
            bus=b.bus,
            parent=b.parent,
            loading_pct=row["current_a"] / b.ampacity_a * 100,
            load_kw=it_kw * b.load_share,
        )
        if row["voltage_pu"] < feeder.min_pu:
            violations.append(
                f"{b.bus} voltage {row['voltage_pu']:.6f} pu below {feeder.min_pu}"
            )
        if row["current_a"] > b.ampacity_a:
            violations.append(
                f"{b.bus} current {row['current_a']:.3f} A exceeds {b.ampacity_a} A"
            )
    if result["loss_kw"] > loss_budget_kw:
        violations.append(
            f"Feeder losses exceed distribution allowance by {result['loss_kw'] - loss_budget_kw:.6g} kW"
        )
    return dict(**result, loss_budget_kw=loss_budget_kw, violations=violations)
