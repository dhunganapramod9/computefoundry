from decimal import Decimal
from math import ceil
from time import perf_counter

from .catalog import RACKS, SWITCH, UNITS, VERSION, rack_for
from .commissioning import commission
from .config import Config
from .equipment import SERVERS
from .fabric import network
from .powerflow import load_flow
from .schedule import schedule
from .support import SWITCH_KW, cost_range


def bank(load: float, size: float, policy: str) -> dict:
    n = ceil(Decimal(str(load)) / Decimal(str(size)))
    count = {"N": n, "N+1": n + 1, "2N": 2 * n}[policy]
    return dict(
        unit_kw=size,
        count=count,
        active=n,
        installed_kw=count * size,
        usable_kw=n * size,
        load_kw=load,
        headroom_kw=n * size - load,
    )


def footprint(c: Config, halls: int, units: int) -> dict:
    cols = max(1, min(4, c.width_m // 14, halls))
    rows = ceil(halls / cols)
    yard_cols = max(1, min(c.width_m, 108) // 6)
    depth = rows * 28 + ceil(units / yard_cols) * 12
    return dict(
        columns=cols,
        rows=rows,
        yard_columns=yard_cols,
        required_depth_m=depth,
        required_width_m=max(14 * cols, min(units, yard_cols) * 6),
        building_m2=halls * 392,
        footprint_m2=halls * 392 + units * 72,
    )


def finance(
    c: Config,
    hardware: float,
    network: float,
    plant: dict,
    area: int,
    energy: float,
    gpus: int,
    peak: float,
    it_kw: float,
) -> dict:
    parts = {
        "compute": hardware,
        "network": network,
        "construction": area * c.build_usd_m2,
        "land": c.width_m * c.depth_m * c.land_usd_m2,
    }
    scenario = {}
    if c.support:
        parts.pop("construction")
        parts["owner_allowance"] = c.support.other_usd
        scenario = cost_range(it_kw, sum(parts.values()))
        parts["construction_with_plant"] = it_kw * 1000 * scenario["usd_per_it_w_high"]
    else:
        parts.update({k: b["count"] * UNITS[k].usd for k, b in plant.items()})
        parts["installation"] = (sum(parts.values()) - parts["land"]) * c.installation
        parts["contingency"] = sum(parts.values()) * c.contingency
    cap = sum(parts.values())
    power = energy * c.usd_kwh
    upkeep = cap * c.maintenance
    annual = power + upkeep
    tco = cap + annual * c.years
    return dict(
        costs=parts,
        cost_range=scenario,
        capex=cap,
        electricity=power,
        maintenance=upkeep,
        opex=annual,
        tco=tco,
        npc=cap + annual * sum((1 + c.discount) ** -i for i in range(1, c.years + 1)),
        usd_gpu=cap / gpus,
        usd_mw=cap * 1000 / peak,
        usd_gpu_hour=tco / (gpus * 8760 * c.utilization * c.years),
        price_sensitivity={str(p): upkeep + power * p for p in (0.8, 1, 1.2)},
    )


def installed(n: int, halls: int, switches: int, plant: dict) -> dict[str, int]:
    quantities = {
        "racks": n,
        "halls": halls,
        "switches": switches,
        "ups": plant["ups"]["count"],
    }
    quantities.update(
        {k + "s": plant[k]["count"] for k in ("transformer", "generator", "cooler")}
    )
    return quantities


def evaluate(c: Config, profile: str, n: int) -> dict:
    if not 1 <= n <= 2048:
        raise ValueError("Supported range 1–2048 racks")
    r = rack_for(c, profile)
    gpus = n * r.gpus
    rails = c.fabric == "eight_rail"
    net = network(rails, n, r.servers)
    if net["spine_ports_used"] > 64:
        raise ValueError("Network exceeds 64 spine ports")
    switches = net["leaves"] + net["spines"]
    switch_kw = SWITCH_KW if c.support else SWITCH["kw"]
    switch_usd = c.support.switch_usd if c.support else SWITCH["usd"]
    extra = c.support.other_it_kw if c.support else 0
    support = switches * switch_kw + extra
    rack_load = round(n * r.kw, 3)
    # A binary roundoff at a service limit can reject a design or add a whole unit.
    it_exact = (
        Decimal(str(rack_load))
        + switches * Decimal(str(switch_kw))
        + Decimal(str(extra))
    )
    it = float(it_exact)
    peak = float(it_exact * Decimal(str(c.pue)))
    avg = (
        rack_load * (c.idle_fraction + (1 - c.idle_fraction) * c.utilization) + support
    ) * c.pue
    ratings = c.support.ratings() if c.support else {k: u.kw for k, u in UNITS.items()}
    plant = {
        k: bank(it if k in ("ups", "cooler") else peak, rating, c.redundancy)
        for k, rating in ratings.items()
    }
    halls = ceil(n / 64) + int(rails)
    space = footprint(c, halls, sum(b["count"] for b in plant.values()))
    liquid = {"air": 0, "hybrid": 0.5, "direct_to_chip": 0.85}[c.cooling] * r.kw * n
    thermal = dict(
        heat_kw=it,
        liquid_kw=liquid,
        air_kw=it - liquid,
        flow_kg_s=liquid / (4.186 * c.delta_c),
        utilization=it / plant["cooler"]["usable_kw"],
        cooling_and_aux_kw=it * (c.pue - 1 - c.distribution_loss),
    )
    costs = finance(
        c,
        n * r.usd,
        switches * switch_usd,
        plant,
        space["building_m2"],
        avg * 8760,
        gpus,
        peak,
        it,
    )
    margins = {
        "grid_kw": c.grid_kw - peak,
        "budget_usd": c.budget_usd - costs["capex"],
        "cooling_limit_kw": c.cooling_limit_kw - it,
        "rack_limit_kw": c.rack_limit_kw - r.kw,
        "width_m": c.width_m - space["required_width_m"],
        "usable_depth_m": c.depth_m * (1 - c.reserve) - space["required_depth_m"],
        "target_gpus": gpus - c.target_gpus,
    }
    margins["gpu_memory_gb"] = r.memory_gb_per_gpu - c.min_gpu_memory_gb
    if profile in SERVERS:
        server = SERVERS[profile].spec
        margins.update(
            rack_u=42 - server.rack_u * r.servers,
            usable_depth_mm=1000 - server.depth_mm,
            usable_width_mm=500 - server.width_mm,
        )
    timeline = None
    if c.plan:
        quantities = installed(n, halls, switches, plant)
        timeline = schedule(c.plan, quantities)
        margins["deadline_days"] = timeline["slack_days"]
    errors = [f"{k}: short by {-v:.6g}" for k, v in margins.items() if v < 0]
    if c.cooling not in r.compatible:
        errors.append(f"{profile} requires {r.compatible[0]}")
    flow = load_flow(c.feeder, it, it * c.distribution_loss) if c.feeder else None
    if flow and flow["converged"]:
        errors.extend(flow["violations"])
    return dict(
        power_flow=flow,
        schedule=timeline,
        id=f"{profile}-{n}",
        profile=profile,
        rack_kw=r.kw,
        support_basis=c.support.basis if c.support else "synthetic",
        other_it_kw=extra,
        compute_kw=rack_load,
        warnings=(
            [
                "Benchmark extrapolation from a typical 60 MW IT basis. Unit prices and exact footprints unknown.",
                "Fixed other IT allowance has no physical layout or individual failure model.",
                "Validate electrical interfaces, site derating and owner allowances before use.",
            ]
            if c.support
            else ["Synthetic plant, construction and networking assumptions."]
        ),
        gpu_memory_gb=r.memory_gb_per_gpu,
        pricing="loaded rack input" if profile in SERVERS else "synthetic",
        server_record=SERVERS[profile].evidence() if profile in SERVERS else None,
        racks=n,
        halls=halls,
        gpus=gpus,
        servers=n * r.servers,
        memory_gb=gpus * r.memory_gb_per_gpu,
        gpu_m2=gpus / space["building_m2"],
        it_kw=it,
        peak_kw=peak,
        average_kw=avg,
        annual_kwh=avg * 8760,
        pue=c.pue,
        loss_kw=it * c.distribution_loss,
        headroom_kw=margins["grid_kw"],
        plant=plant,
        thermal=thermal,
        space=space,
        network=dict(
            **net,
            support_kw=support,
            switch_kw=switch_kw,
            switch_usd=switch_usd,
            total_switch_kw=switch_kw * switches,
        ),
        margins=margins,
        violations=errors,
        **costs,
    )


def solve(c: Config, timeout: float | None = None) -> dict:
    start = perf_counter()
    candidates: list[dict] = []
    rejected = []
    limits = {}
    checked = 0
    keys = (
        sorted(c.rack_prices_usd)
        if c.hardware == "catalog"
        else list(RACKS)
        if c.hardware == "auto"
        else [c.hardware]
    )
    for key in keys:
        r = rack_for(c, key)
        low = ceil(c.target_gpus / r.gpus)
        maximum = 256 // r.servers if c.fabric == "eight_rail" else 2048
        if c.commissioning:
            low = maximum = c.commissioning.racks
        if low > maximum:
            rejected.append(
                dict(
                    profile=key,
                    violations=[f"Network supports at most {maximum * r.gpus} GPUs"],
                )
            )
            continue
        for n in range(low, maximum + 1):
            if timeout is not None and perf_counter() - start > timeout:
                return dict(status="TIMEOUT", checked=checked, designs=[])
            d = evaluate(c, key, n)
            checked += 1
            if d["violations"]:
                if n == low:
                    rejected.append(dict(profile=key, violations=d["violations"]))
                limits[key] = d["violations"]
                break
            if d["power_flow"] and not d["power_flow"]["converged"]:
                rejected.append(
                    dict(
                        profile=key,
                        violations=[
                            f"Feeder did not converge at {n} racks. Feasibility unresolved."
                        ],
                    )
                )
                return dict(
                    status="UNKNOWN",
                    hash=c.digest(),
                    inputs=c.model_dump(),
                    checked=checked,
                    designs=[],
                    rejected=rejected,
                    limits=limits,
                    frontier=[],
                    gap=None,
                )
            candidates.append(d)
        else:
            limits[key] = [
                "Fixed batch inventory" if c.commissioning else "Network port limit"
            ]
    # In descending capacity order only the cheapest prior capex at each
    # power level can dominate. Both metrics grow within each profile.
    frontier: list[dict] = []
    best: dict[str, dict] = {}
    for d in sorted(
        candidates, key=lambda x: (-x["gpus"], x["capex"], x["annual_kwh"])
    ):
        if not any(
            b["capex"] <= d["capex"]
            and b["annual_kwh"] <= d["annual_kwh"]
            and (
                b["capex"] < d["capex"]
                or b["annual_kwh"] < d["annual_kwh"]
                or b["gpus"] > d["gpus"]
            )
            for b in best.values()
        ):
            frontier.append(d)
        best[d["profile"]] = d
    selected: dict[str, dict] = {}
    if frontier:
        for label, metric in [
            ("Minimum CAPEX", "capex"),
            ("Minimum energy", "annual_kwh"),
            ("Minimum OPEX", "opex"),
            ("Maximum compute", "gpus"),
            ("Smallest footprint", "footprint_m2"),
        ]:

            def score(x: dict, metric: str = metric) -> float:
                if metric == "gpus":
                    return -x["gpus"]
                if metric == "footprint_m2":
                    return x["space"][metric]
                return x[metric]

            # Footprint is a separate objective outside the plotted frontier.
            win = min(candidates, key=score)
            selected.setdefault(win["id"], dict(**win, objectives=[]))[
                "objectives"
            ].append(label)
        for key in best:
            top = max(
                (d for d in candidates if d["profile"] == key), key=lambda d: d["gpus"]
            )
            selected.setdefault(top["id"], dict(**top, objectives=[]))[
                "objectives"
            ].append(f"{key} ceiling")
        for d in selected.values():
            if c.commissioning:
                quantities = installed(
                    d["racks"],
                    d["halls"],
                    d["network"]["leaves"] + d["network"]["spines"],
                    d["plant"],
                )
                d["commissioning"] = commission(c, d, quantities)
                d["warnings"].append(
                    "Fixed inventory. OPTIMAL covers final sizing only. Check commissioning service separately."
                )
            if (
                d["peak_kw"] > c.grid_kw
                or sum(d["costs"].values()) > c.budget_usd
                or d["gpus"] < c.target_gpus
                or min(d["margins"].values()) < 0
            ):
                raise ArithmeticError("Invalid candidate")
    return dict(
        status="OPTIMAL" if selected else "INFEASIBLE",
        model=VERSION,
        hash=c.digest(),
        inputs=c.model_dump(),
        checked=checked,
        algorithm="exact homogeneous enumeration",
        gap=0 if selected else None,
        seed=None,
        rejected=rejected,
        limits=limits,
        designs=list(selected.values()),
        frontier=[[d["gpus"], d["capex"], d["electricity"]] for d in frontier],
    )
