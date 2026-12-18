import json
from itertools import product
from math import sqrt
from pathlib import Path

import networkx as nx
import pytest

from foundry import layout, parse, simulate, solve
from foundry.audit import reconcile
from foundry.config import dump
from foundry.engine import evaluate
from foundry.powerflow import sweep
from foundry.report import export
from foundry.schedule import Plan, schedule

EXAMPLE = Path("examples/delivery.yaml").read_text()
KEY = "dgx-h100@2026-10-17"


def test_closed_form_two_bus():
    # Three-phase resistive load flow, receiving phase V solves V²-EV+RP/3=0.
    e = 11000 / sqrt(3)
    v = (e + sqrt(e**2 - 4 * 0.7 * 1e6 / 3)) / 2
    a = 1e6 / (3 * v)
    r = sweep(11, [0], [0.7], [1000])
    assert r["buses"][0]["voltage_pu"] == pytest.approx(v / e, abs=1e-10)
    assert r["buses"][0]["current_a"] == pytest.approx(a, abs=1e-8)
    assert r["loss_kw"] == pytest.approx(3 * a * a * 0.7 / 1000, abs=1e-8)
    assert r["balance_error_kva"] < 1e-7
    assert not sweep(11, [0], [0.7], [1000], limit=1)["converged"]


@pytest.mark.parametrize(
    "old,new",
    [
        ("parent: main", "parent: west"),
        ("bus: west", "bus: east"),
        ("load_share: 0.4", "load_share: 0.1"),
        ("after: [Design]", "after: [Missing]"),
        ("after: [Permits]", "after: [Integrated tests]"),
        ("per_day: 4", "per_day: 0"),
        ("2027-09-30", "2027-09-31"),
        ("dgx-h100", "dgx-b200"),
    ],
)
def test_invalid_study(old, new):
    with pytest.raises(ValueError):
        parse(EXAMPLE.replace(old, new))


@pytest.mark.parametrize(
    "old,new,reason",
    [
        ("min_pu: 0.95", "min_pu: 1", "voltage"),
        ("pue: 1.25", "pue: 1.25\ndistribution_loss: 0", "losses"),
        ("2027-09-30", "2027-08-17", "deadline_days"),
        ("target_gpus: 256", "target_gpus: 2049", "at most 2048"),
    ],
)
def test_rejected(old, new, reason):
    r = solve(parse(EXAMPLE.replace(old, new)))
    assert r["status"] == "INFEASIBLE"
    assert reason in r["rejected"][0]["violations"][0]


def test_unknown_voltage():
    r = solve(parse(EXAMPLE.replace("12.47", "0.1")))
    assert r["status"] == "UNKNOWN" and r["gap"] is None and not r["designs"]


def test_constraints_and_export():
    c = parse(EXAMPLE)
    assert parse(dump(c)).digest() == c.digest()
    result = solve(c)
    d = max(result["designs"], key=lambda d: d["racks"])
    assert d["racks"] == 59
    assert result["limits"][KEY] == ["main current 130.527 A exceeds 130.0 A"]
    assert d["power_flow"]["balance_error_kva"] < 1e-6
    assert d["peak_kw"] == pytest.approx(d["it_kw"] * 1.25)
    scene = layout(c, d)
    assert len(scene["floors"]) == 2
    assert scene["cable_m"] == pytest.approx(
        sum(x["links"] * x["length_m"] for x in scene["cables"])
    )
    obj = json.loads(export(c, result, d, scene, "json"))
    assert reconcile(obj)["passed"]
    obj["result"]["designs"][-1]["schedule"]["days"] += 1
    assert not reconcile(obj)["passed"]
    obj["result"]["designs"][-1]["schedule"]["days"] -= 1
    obj["scene"]["cables"][0]["links"] += 1
    assert not reconcile(obj)["passed"]
    assert b"design.schedule.tasks.0.finish" in export(c, result, d, scene, "csv")


def test_fabric_capacity_and_failure():
    c = parse(EXAMPLE)
    d = evaluate(c, KEY, 16)
    scene = layout(c, d)
    g = nx.Graph()
    for row in scene["cables"]:
        g.add_edge(row["source"], row["target"], capacity=row["links"])
    for box in scene["boxes"]:
        if box["kind"] == "rack":
            g.add_edge(
                "left" if int(box["id"].split("-")[1]) <= 8 else "right",
                box["id"],
                capacity=32,
            )
    assert nx.maximum_flow_value(g, "left", "right") == 256
    g.remove_node("leaf-01")
    assert nx.maximum_flow_value(g, "left", "right") == 224
    impact = simulate(c, d, scene, "leaf-01")
    assert len(impact["degraded"]) == 8 and impact["lost_gpus"] == 0
    assert "3.125%" in simulate(c, d, scene, "spine-01")["warning"]
    assert evaluate(c, KEY, 64)["network"]["spine_ports_used"] == 64
    with pytest.raises(ValueError, match="64 spine"):
        evaluate(c, KEY, 65)


def test_partial_group_boundary():
    c = parse(EXAMPLE.replace("servers_per_rack: 4", "servers_per_rack: 3"))
    scene = layout(c, evaluate(c, KEY, 11))
    assert (
        sorted(row["links"] for row in scene["cables"] if row["target"] == "rack-11")
        == [1] * 8 + [2] * 8
    )


def test_path_float_and_quantity():
    c = parse(EXAMPLE)
    d = evaluate(c, KEY, 8)
    assert d["schedule"]["ready"] == "2027-08-18"
    assert c.plan
    g = c.plan.graph()
    rows = {t["task"]: t for t in d["schedule"]["tasks"]}
    assert rows["Rack install"]["days"] == 5
    paths = [
        path
        for a, b in product(g, g)
        if not g.in_degree(a) and not g.out_degree(b)
        for path in nx.all_simple_paths(g, a, b)
    ]
    for name, row in rows.items():
        longest = max(
            sum(rows[k]["days"] for k in path) for path in paths if name in path
        )
        assert row["float_days"] == 226 - longest
        assert row["critical"] == (longest == 226)
    for delay in (0, 13, 14, 30):
        amended = c.plan.model_dump()
        amended["tasks"]["Transformer delivery"]["days"] += delay
        updated = evaluate(
            c.model_copy(update={"plan": Plan.model_validate(amended)}), KEY, 8
        )
        assert updated["schedule"]["days"] == 226 + max(
            0, delay - rows["Transformer delivery"]["float_days"]
        )
    milestone = Plan(
        start="2028-02-28",
        deadline="2028-02-29",
        tasks={"Test": {"days": 1}, "Ready": {"days": 0, "after": ["Test"]}},
    )
    assert schedule(milestone, {})["slack_days"] == 0
