"""Reconcile a US reference export from the BOM, without importing the solver.

Run standalone with Python and a JSON export. Repeated constants are intentional:
the reference calculation should detect unintended changes to the production model.
"""

import json
from collections import Counter
from datetime import date
from decimal import ROUND_CEILING, Decimal
from pathlib import Path


def dec(x: object) -> Decimal:
    n = Decimal(str(x))
    if not n.is_finite():
        raise ValueError("Nonfinite audit input")
    return n


def _handover_errors(
    cfg: dict, d: dict, finishes: dict[str, int], watts: int
) -> list[str]:
    """Reconstruct baseline service from the claimed energized counts and dates."""
    spec = cfg["commissioning"]
    baseline = d["commissioning"]["scenarios"][0]
    if baseline["status"] == "UNKNOWN":
        return ["unresolved baseline"]
    start = date.fromisoformat(cfg["plan"]["start"])

    def offset(iso: str) -> int:
        return (date.fromisoformat(iso) - start).days

    end = offset(spec["until"])
    if not 0 < end <= 3650:
        raise ValueError("Invalid commissioning horizon")
    gates = max(
        finishes[spec[key]] for key in ("power_task", "cooling_task", "fabric_task")
    )
    releases = {offset(t["date"]): dec(t["kw"]) for t in spec["grid"]}
    per = cfg["servers_per_rack"]
    racks = d["racks"]
    history: list[int] = []
    errors = set()
    for row in baseline["timeline"]:
        day = offset(row["start"])
        stop = offset(row["finish"])
        if not len(history) == day < stop <= end or stop - day != row["days"]:
            return ["invalid interval coverage"]
        limit = releases[max(t for t in releases if t <= day)]
        if dec(row["grid_kw"]) != limit or any(day < t < stop for t in releases):
            errors.add("grid release")
        n = row["energized_racks"]
        tested = 0
        for batch in spec["batches"]:
            if finishes[batch["tested"]] > day:
                break
            tested += batch["racks"]
        if not 0 <= n <= tested or (n and day < gates):
            errors.add("premature energization")
        nodes = (racks if spec["switch_policy"] == "full" else n) * per
        switches = 32 + 8 * ((nodes + 31) // 32)
        online = bool(row["switches"])
        if online:
            if row["switches"] != switches or day < gates:
                errors.add("switch inventory")
            it = (watts * n * per + 1716 * switches) / Decimal(1000) + dec(
                cfg["support"]["other_it_kw"]
            )
            peak = it * dec(cfg["pue"])
            if peak + dec(spec["reserve_kw"]) > limit:
                errors.add("grid capacity")
        else:
            if n:
                errors.add("offline fabric")
            it = peak = Decimal(0)
        if abs(dec(row["peak_kw"]) - peak) > Decimal("0.000001") or abs(
            dec(row["it_kw"]) - it
        ) > Decimal("0.000001"):
            errors.add("power balance")
        history.extend([n] * (stop - day))
    if len(history) != end:
        return ["incomplete timeline"]
    # A rack is accepted iff present today and on every prior test day.
    test = spec["acceptance_days"]
    active = [min(history[i - test : i + 1]) if i >= test else 0 for i in range(end)]
    blocks = [n * per * 8 // spec["block_gpus"] for n in active]
    for row in baseline["timeline"]:
        for i in range(offset(row["start"]), offset(row["finish"])):
            if (row["operational_racks"], row["gpus"], row["blocks"]) != (
                active[i],
                active[i] * per * 8,
                blocks[i],
            ):
                errors.add("accepted capacity")
    if sum(blocks) * 24 * spec["block_gpus"] != baseline["block_gpu_hours"]:
        errors.add("block GPU-hours")
    ready = [n >= spec["required_blocks"] for n in blocks]
    for field, length in [("first", 1), ("sustained", spec["sustain_days"])]:
        expected = next(
            (i for i in range(end - length + 1) if all(ready[i : i + length])), None
        )
        observed = offset(baseline[field]) if baseline[field] else None
        if observed != expected:
            errors.add(field + " date")
    if baseline["status"] != ("READY" if baseline["sustained"] else "SHORTFALL"):
        errors.add("service status")
    return sorted(errors)


def reconcile(study: dict) -> dict:
    result = study["result"]
    cfg = result["inputs"]
    support = cfg.get("support")
    if not support or support["basis"] != "us-ai-2026":
        raise ValueError("Audit requires a us-ai-2026 JSON export")
    d = next((x for x in result["designs"] if x["id"] == study["selected"]), None)
    if d is None:
        raise ValueError("Missing selected design")
    checks = []

    def check(
        field: str, actual: object, expected: object, tolerance: str = "0"
    ) -> None:
        ok = abs(dec(actual) - dec(expected)) <= dec(tolerance)
        checks.append(
            {
                "field": field,
                "observed": str(actual),
                "expected": str(expected),
                "pass": ok,
            }
        )

    boxes = study["scene"]["boxes"]
    amounts = Counter(b["kind"] for b in boxes)
    racks = amounts["rack"]
    count = racks * cfg["servers_per_rack"]
    # DGX user guide system AC maximum (W), aggregate GPU memory (GB) and rack units.
    specs = {
        "dgx-h100@2026-10-17": (10200, 640, 8),
        "dgx-h200@2026-10-17": (10200, 1128, 8),
        "dgx-b200@2026-10-17": (14300, 1440, 10),
        "dgx-b300@2026-11-10": (15000, 2304, 10),
    }
    watts, memory, units = specs[d["profile"]]
    check("racks", d["racks"], racks)
    check("servers", d["servers"], count)
    check("accelerators", d["gpus"], count * 8)
    check("memory GB", d["memory_gb"], count * memory)
    check("rack space excess", max(0, units * cfg["servers_per_rack"] - 42), 0)
    check("memory shortfall", max(0, cfg["min_gpu_memory_gb"] - memory // 8), 0)
    check("GPU shortfall", max(0, cfg["target_gpus"] - count * 8), 0)
    rails = cfg.get("fabric") == "eight_rail"
    check(
        "leaf switches",
        amounts["leaf"],
        8 * ((count + 31) // 32) if rails else (racks + 31) // 32,
    )
    check("spine switches", amounts["spine"], 32 if rails else 4)
    if rails:
        ports: Counter[str] = Counter()
        for cable in study["scene"]["cables"]:
            for end in ("source", "target"):
                ports[cable[end]] += cable["links"]
        for box in boxes:
            used = ports[box["id"]]
            if box["kind"] == "rack":
                check(box["id"] + " NIC links", used, 8 * cfg["servers_per_rack"])
            if box["kind"] == "spine":
                check(box["id"] + " links", used, amounts["leaf"])
            if box["kind"] == "leaf":
                check(box["id"] + " excess ports", max(0, used - 64), 0)
    if cfg.get("feeder"):
        flow = d["power_flow"]
        losses = sum(dec(b["loss_kw"]) for b in flow["buses"])
        check(
            "source balance kW", flow["source_kw"], dec(d["it_kw"]) + losses, "0.0001"
        )
        check("loss excess kW", max(0, losses - dec(d["loss_kw"])), 0, "0.000001")
    switches = amounts["leaf"] + amounts["spine"]
    if plan := cfg.get("plan"):
        quantities = {
            "halls": len(study["scene"]["floors"]),
            "racks": racks,
            "switches": switches,
            "ups": amounts["ups"],
        }
        quantities.update(
            {k + "s": amounts[k] for k in ("transformer", "generator", "cooler")}
        )
        # Relax predecessor bounds from zero, independent of task or export order.
        tasks = plan["tasks"]
        finishes = dict.fromkeys(tasks, 0)
        for _ in range(len(tasks)):
            for name, t in tasks.items():
                rate = t["per_day"]
                extra = (quantities[t["quantity"]] + rate - 1) // rate if rate else 0
                finishes[name] = (
                    max((finishes[p] for p in t["after"]), default=0)
                    + t["days"]
                    + extra
                )
        start = date.fromisoformat(plan["start"])
        ready = max(finishes.values())
        timeline = d["schedule"]
        check("project days", timeline["days"], ready)
        check(
            "ready date offset",
            (date.fromisoformat(timeline["ready"]) - start).days,
            ready,
        )
        check(
            "deadline slack",
            timeline["slack_days"],
            (date.fromisoformat(plan["deadline"]) - start).days - ready,
        )
        exported = {t["task"]: t for t in timeline["tasks"]}
        for name, finish in finishes.items():
            check(name + " finish", exported[name]["finish_day"], finish)
        if cfg.get("commissioning"):
            errors = _handover_errors(cfg, d, finishes, watts)
            check(
                "baseline commissioning"
                + (" / " + ", ".join(errors) if errors else ""),
                len(errors),
                0,
            )
    servers = count * watts
    fixed = switches * 1716 + dec(support["other_it_kw"]) * 1000
    it = servers + fixed
    grid = it * dec(cfg["pue"])
    check(
        "rack limit excess W",
        max(0, watts * cfg["servers_per_rack"] - 1000 * dec(cfg["rack_limit_kw"])),
        0,
    )
    check("grid excess W", max(0, grid - 1000 * dec(cfg["grid_kw"])), 0)
    check("cooling excess W", max(0, it - 1000 * dec(cfg["cooling_limit_kw"])), 0)
    check("IT kW", d["it_kw"], it / 1000, "0.000001")
    check("heat kW", d["thermal"]["heat_kw"], it / 1000, "0.000001")
    check("facility kW", d["peak_kw"], grid / 1000, "0.000001")
    check(
        "placed IT kW",
        sum(dec(b["kw"]) for b in boxes if b["kind"] in ("rack", "leaf", "spine")),
        it / 1000 - dec(support["other_it_kw"]),
        "0.000001",
    )
    pf = dec(support["power_factor"])
    for kind, demand, capacity in [
        ("ups", it, 1200000 * pf),
        ("transformer", grid, 2500000 * pf),
        ("generator", grid, min(dec(3000000), 3750000 * pf)),
        ("cooler", it, 2000000 * dec(support["chiller_fraction"])),
    ]:
        n = int((demand / capacity).to_integral_value(rounding=ROUND_CEILING))
        reserve = {"N": 0, "N+1": 1, "2N": n}[cfg["redundancy"]]
        check(kind + " count", amounts[kind], n + reserve)
        check(kind + " bank count", d["plant"][kind]["count"], n + reserve)
        check(
            kind + " usable kW",
            d["plant"][kind]["usable_kw"],
            capacity * n / 1000,
            "0.000001",
        )
    # Equivalent hours split into fully loaded hours and idle hours.
    full = dec(cfg["utilization"]) * 8760
    annual = (
        (it * full + (8760 - full) * (servers * dec(cfg["idle_fraction"]) + fixed))
        * dec(cfg["pue"])
        / 1000
    )
    check("annual kWh", d["annual_kwh"], annual, "0.0001")
    electricity = annual * dec(cfg["usd_kwh"])
    check("electricity USD", d["electricity"], electricity, "0.01")
    land = cfg["width_m"] * cfg["depth_m"] * dec(cfg["land_usd_m2"])
    subtotal = (
        racks * dec(cfg["rack_prices_usd"][d["profile"]])
        + switches * dec(support["switch_usd"])
        + dec(support["other_usd"])
        + land
    )
    cap = subtotal + 16 * it
    check("low CAPEX USD", d["cost_range"]["capex_low"], subtotal + 14 * it, "0.01")
    check("high CAPEX USD", d["capex"], cap, "0.01")
    check("line items USD", sum(dec(v) for v in d["costs"].values()), cap, "0.01")
    check("budget excess USD", max(0, cap - dec(cfg["budget_usd"])), 0)
    opex = electricity + cap * dec(cfg["maintenance"])
    check("annual OPEX USD", d["opex"], opex, "0.01")
    check("TCO USD", d["tco"], cap + cfg["years"] * opex, "0.01")
    return {
        "scope": "Calculation reconciliation only. No engineering approval.",
        "design": d["id"],
        "passed": all(c["pass"] for c in checks),
        "checks": checks,
    }


def audit_file(path: Path) -> int:
    try:
        report = reconcile(json.loads(path.read_text(), parse_float=Decimal))
    except (ArithmeticError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise ValueError(f"Invalid or incomplete export: {error}") from error
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("export", type=Path)
    try:
        raise SystemExit(audit_file(parser.parse_args().export))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
