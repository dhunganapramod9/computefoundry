"""Event-driven handover of a fixed eight-rail installation."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from math import ceil
from typing import TYPE_CHECKING, Annotated, Literal

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field

from .fabric import network
from .powerflow import load_flow
from .schedule import Plan, schedule

if TYPE_CHECKING:
    from .config import Config

Policy = Literal["full", "staged"]
Day = Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\d$")]
STAGES = ("ordered", "delivered", "installed", "tested")


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )


class Release(Input):
    date: Day
    kw: float = Field(ge=0, le=1e9)


class Batch(Input):
    racks: int = Field(ge=1, le=256)
    ordered: str
    delivered: str
    installed: str
    tested: str


class Alternative(Input):
    name: str = Field(min_length=1, max_length=60, pattern=r"\S")
    task_days: dict[str, Annotated[int, Field(ge=0, le=3650)]] = Field(
        default_factory=dict
    )
    switch_policy: Policy | None = None


class Commissioning(Input):
    until: Day
    block_gpus: int = Field(ge=1, le=2048)
    required_blocks: int = Field(ge=1, le=2048)
    sustain_days: int = Field(ge=1, le=3650)
    acceptance_days: int = Field(ge=0, le=3650)
    reserve_kw: float = Field(ge=0, le=1e9)
    power_task: str
    cooling_task: str
    fabric_task: str
    switch_policy: Policy
    grid: list[Release] = Field(min_length=1, max_length=64)
    batches: list[Batch] = Field(min_length=1, max_length=16)
    alternatives: list[Alternative] = Field(default_factory=list, max_length=8)

    @property
    def racks(self) -> int:
        return sum(b.racks for b in self.batches)

    def check(self, c: Config) -> None:
        plan = c.plan
        if not plan or not c.feeder or c.fabric != "eight_rail":
            raise ValueError("Commissioning requires plan, feeder and eight_rail")
        total = self.racks * c.servers_per_rack * 8
        if (
            not c.target_gpus <= total <= 2048
            or self.required_blocks * self.block_gpus > total
        ):
            raise ValueError("Batch inventory must cover both targets within 2048 GPUs")
        days = (date.fromisoformat(self.until) - date.fromisoformat(plan.start)).days
        if not self.sustain_days <= days <= 3650:
            raise ValueError("Study must cover sustain_days and span at most 3650 days")
        if self.grid[0].date != plan.start:
            raise ValueError("Specify grid kW from the plan start, including zero")
        previous = ""
        for step in self.grid:
            date.fromisoformat(step.date)
            if not previous < step.date < self.until or step.kw > c.grid_kw:
                raise ValueError(
                    "Grid steps must increase in date before until and respect grid_kw"
                )
            previous = step.date
        graph = plan.graph()
        if {self.power_task, self.cooling_task, self.fabric_task} - plan.tasks.keys():
            raise ValueError("Unknown infrastructure task")
        for batch in self.batches:
            tasks = [getattr(batch, stage) for stage in STAGES]
            if set(tasks) - plan.tasks.keys() or any(
                a not in nx.ancestors(graph, b)
                for a, b in zip(tasks, tasks[1:], strict=False)
            ):
                raise ValueError(
                    "Each batch needs a dependency chain from ordered through tested"
                )
        names = {"Baseline"}
        for alt in self.alternatives:
            if alt.name in names or alt.task_days.keys() - plan.tasks.keys():
                raise ValueError("Use unique alternative names and known tasks")
            names.add(alt.name)


def _curve(c: Config, d: dict, policy: Policy) -> list[dict]:
    """A prefix can only reduce final bank duties. Recheck each feeder state."""
    assert c.feeder
    curve = []
    for n in range(d["racks"] + 1):
        net = network(True, d["racks"] if policy == "full" else n, c.servers_per_rack)
        switches = net["leaves"] + net["spines"]
        it = (
            n * Decimal(str(d["rack_kw"]))
            + switches * Decimal(str(d["network"]["switch_kw"]))
            + Decimal(str(d["other_it_kw"]))
        )
        peak = it * Decimal(str(c.pue))
        flow = load_flow(c.feeder, float(it), float(it) * c.distribution_loss)
        if not flow["converged"]:
            raise ArithmeticError(f"Unresolved feeder at {n} racks")
        if flow["violations"]:
            break
        curve.append(
            dict(
                switches=switches,
                it_kw=float(it),
                peak_kw=peak,
                min_pu=min(row["voltage_pu"] for row in flow["buses"]),
                max_loading_pct=max(row["loading_pct"] for row in flow["buses"]),
            )
        )
    return curve


def _replay(
    spec: Commissioning, plan: Plan, d: dict, calendar: dict, curve: list[dict]
) -> dict:
    """Use half-open windows, processing coincident changes together."""
    start = date.fromisoformat(plan.start)

    def offset(iso: str) -> int:
        return (date.fromisoformat(iso) - start).days

    def iso(day: int) -> str:
        return (start + timedelta(days=day)).isoformat()

    end = offset(spec.until)
    finishes = {t["task"]: t["finish_day"] for t in calendar["tasks"]}
    gates = {
        name: finishes[name]
        for name in (spec.power_task, spec.cooling_task, spec.fabric_task)
    }
    releases = {offset(r.date): r.kw for r in spec.grid}
    events = set(releases) | set(gates.values()) | {end}
    milestones = []
    first = 1
    for batch in spec.batches:
        stages = {s: finishes[getattr(batch, s)] for s in STAGES}
        events.update(stages.values())
        milestones.append(
            dict(first_rack=first, last_rack=first + batch.racks - 1, **stages)
        )
        first += batch.racks
    cuts = sorted(day for day in events if day <= end)
    grid = 0.0
    # Index i is rack i+1. Shedding a suffix preserves prior test credit only
    # for still-powered racks. A returning rack starts acceptance from zero.
    accepted_at: list[int] = []
    rows = []
    gpu_per_rack = d["gpus"] // d["racks"]
    needed = ceil(spec.required_blocks * spec.block_gpus / gpu_per_rack)
    for day, stop in zip(cuts, cuts[1:], strict=False):
        grid = releases.get(day, grid)
        waiting = [name for name, t in gates.items() if t > day]
        tested = 0
        for batch, stage in zip(spec.batches, milestones, strict=True):
            if stage["tested"] > day:
                if tested < needed:
                    waiting.append(
                        next(getattr(batch, s) for s in STAGES if stage[s] > day)
                    )
                break
            tested = stage["last_rack"]
        allowed = Decimal(str(grid)) - Decimal(str(spec.reserve_kw))
        limit = next(
            (i - 1 for i, x in enumerate(curve) if x["peak_kw"] > allowed),
            len(curve) - 1,
        )
        online = all(t <= day for t in gates.values()) and limit >= 0
        powered = min(tested, limit) if online else 0
        del accepted_at[powered:]
        accepted_at.extend([day + spec.acceptance_days] * (powered - len(accepted_at)))
        power = (
            {**curve[powered], "peak_kw": float(curve[powered]["peak_kw"])}
            if online
            else dict(
                switches=0, it_kw=0.0, peak_kw=0.0, min_pu=None, max_loading_pct=None
            )
        )
        blockers = waiting.copy()
        deficit = None
        if needed >= len(curve):
            blockers.append("Feeder limit")
        else:
            gap = curve[needed]["peak_kw"] - allowed
            deficit = float(max(Decimal(0), gap))
            if gap > 0:
                blockers.append(
                    f"Grid short {gap.normalize():f} kW for {needed} racks including reserve"
                )
        boundaries = sorted({day, stop} | {t for t in accepted_at if day < t < stop})
        for left, right in zip(boundaries, boundaries[1:], strict=False):
            active = sum(t <= left for t in accepted_at)
            gpus = active * gpu_per_rack
            blocks = gpus // spec.block_gpus
            reasons = blockers.copy()
            if active < min(needed, powered):
                reasons.append(f"{min(needed, powered) - active} racks in acceptance")
            rows.append(
                dict(
                    start=iso(left),
                    finish=iso(right),
                    days=right - left,
                    grid_kw=grid,
                    target_deficit_kw=deficit,
                    **power,
                    tested_prefix=tested,
                    energized_racks=powered,
                    operational_racks=active,
                    gpus=gpus,
                    blocks=blocks,
                    blockers=reasons,
                )
            )
    for milestone in milestones:
        for key in STAGES:
            milestone[key] = iso(milestone[key])
    return dict(milestones=milestones, timeline=rows, **_service(rows, spec))


def _service(rows: list[dict], spec: Commissioning) -> dict:
    first = None
    sustained = None
    current = None
    streak = 0
    hours = 0
    for row in rows:
        hours += row["days"] * 24 * row["blocks"] * spec.block_gpus
        if row["blocks"] < spec.required_blocks:
            streak = 0
            current = None
            continue
        first = first or row["start"]
        current = current or row["start"]
        streak += row["days"]
        if streak >= spec.sustain_days and not sustained:
            sustained = current
    return dict(
        status="READY" if sustained else "SHORTFALL",
        first=first,
        sustained=sustained,
        block_gpu_hours=hours,
    )


def commission(c: Config, d: dict, quantities: dict[str, int]) -> dict:
    spec = c.commissioning
    assert spec and c.plan
    curves: dict[str, list[dict]] = {}
    results: list[dict] = []
    for alt in [Alternative(name="Baseline"), *spec.alternatives]:
        policy = alt.switch_policy or spec.switch_policy
        tasks = dict(c.plan.tasks)
        for key, days in alt.task_days.items():
            tasks[key] = tasks[key].model_copy(update={"days": days})
        calendar = schedule(c.plan.model_copy(update={"tasks": tasks}), quantities)
        try:
            if policy not in curves:
                curves[policy] = _curve(c, d, policy)
            replay = _replay(spec, c.plan, d, calendar, curves[policy])
        except ArithmeticError as exc:
            replay = dict(
                status="UNKNOWN",
                reason=str(exc),
                first=None,
                sustained=None,
                block_gpu_hours=None,
                timeline=[],
                milestones=[],
            )
        base = results[0] if results else replay
        gain = None
        if base["sustained"] and replay["sustained"]:
            gain = (
                date.fromisoformat(base["sustained"])
                - date.fromisoformat(replay["sustained"])
            ).days
        results.append(
            dict(
                name=alt.name,
                switch_policy=policy,
                days_gained=gain,
                construction_slack_days=calendar["slack_days"],
                **replay,
            )
        )
    eligible = [
        s for s in results if s["sustained"] and s["construction_slack_days"] >= 0
    ]
    earliest = min((s["sustained"] for s in eligible), default=None)
    return dict(
        earliest_scenarios=[s["name"] for s in eligible if s["sustained"] == earliest],
        reserve_kw=spec.reserve_kw,
        acceptance_days=spec.acceptance_days,
        block_gpus=spec.block_gpus,
        required_blocks=spec.required_blocks,
        sustain_days=spec.sustain_days,
        until=spec.until,
        scenarios=results,
    )
