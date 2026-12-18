"""Finish-to-start critical path scheduling with calendar-day durations."""

from __future__ import annotations

from datetime import date, timedelta
from math import ceil
from typing import Literal

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Work(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    days: int = Field(ge=0, le=3650)
    after: list[str] = Field(default_factory=list, max_length=80)
    quantity: (
        Literal[
            "racks", "halls", "switches", "transformers", "generators", "coolers", "ups"
        ]
        | None
    ) = None
    per_day: int | None = Field(default=None, gt=0, le=100000)

    @model_validator(mode="after")
    def rate(self):
        if (self.quantity is None) != (self.per_day is None):
            raise ValueError("Supply both quantity and per_day")
        return self


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    start: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    deadline: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    tasks: dict[str, Work] = Field(min_length=1, max_length=80)

    def graph(self) -> nx.DiGraph[str]:
        g: nx.DiGraph[str] = nx.DiGraph()
        g.add_nodes_from(self.tasks)
        for name, t in self.tasks.items():
            if not name.strip() or len(name) > 60:
                raise ValueError("Use task names of 1–60 characters")
            if set(t.after) - self.tasks.keys():
                raise ValueError(f"Unknown predecessor for {name}")
            g.add_edges_from((p, name) for p in t.after)
        return g

    @model_validator(mode="after")
    def validate_plan(self):
        start = date.fromisoformat(self.start)
        if not 1900 <= start.year <= 3000 or date.fromisoformat(self.deadline) < start:
            raise ValueError("Invalid start or deadline")
        if not nx.is_directed_acyclic_graph(self.graph()):
            raise ValueError("Schedule dependency cycle")
        return self


def schedule(plan: Plan, quantities: dict[str, int]) -> dict:
    g = plan.graph()
    start = date.fromisoformat(plan.start)

    def iso(day: int) -> str:
        if day > (date.max - start).days:
            raise ValueError("Schedule exceeds calendar range")
        return (start + timedelta(days=day)).isoformat()

    order = list(nx.lexicographical_topological_sort(g))
    rows: dict[str, dict] = {}
    for key in order:
        task = plan.tasks[key]
        qty = quantities[task.quantity] if task.quantity else 0
        duration = task.days + (ceil(qty / task.per_day) if task.per_day else 0)
        early = max((rows[p]["finish_day"] for p in task.after), default=0)
        rows[key] = dict(
            task=key,
            quantity=qty,
            days=duration,
            start_day=early,
            finish_day=early + duration,
            start=iso(early),
            finish=iso(early + duration),
        )
    total = max(row["finish_day"] for row in rows.values())
    for key in reversed(order):
        row = rows[key]
        last = (
            min((rows[s]["latest_day"] for s in g.successors(key)), default=total)
            - row["days"]
        )
        row.update(
            latest_day=last,
            float_days=last - row["start_day"],
            critical=last == row["start_day"],
        )
    return dict(
        days=total,
        ready=iso(total),
        slack_days=(date.fromisoformat(plan.deadline) - start).days - total,
        tasks=list(rows.values()),
    )
