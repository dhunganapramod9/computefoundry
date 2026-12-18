import json
import runpy
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from foundry import layout, parse, simulate, solve
from foundry.api import app
from foundry.audit import reconcile
from foundry.report import export

RAW = Path("examples/texas.yaml").read_text()


def test_exact_grid_boundary():
    exact = solve(parse(RAW.replace("80 MW", "75045.105 kW")))
    assert exact["status"] == "OPTIMAL"
    assert exact["designs"][0]["headroom_kw"] == 0
    below = solve(parse(RAW.replace("80 MW", "75045.104 kW")))
    assert below["status"] == "INFEASIBLE"


def test_published_tables():
    result = runpy.run_path("benchmarks/superpod.py")["compare"]()
    assert all(c["matches_table_2"] for c in result["density_checks"])
    assert result["modeled_compute_w"] == 1295400
    assert result["unmodeled_w"] == 132992
    assert (
        abs(result["heat_from_reference_w_btu_h"] - result["published_heat_btu_h"]) < 3
    )


@pytest.mark.parametrize("policy", ["N", "N+1", "2N"])
def test_sizing_and_outages(policy):
    c = parse(RAW.replace("N+1", policy))
    r = solve(c)
    assert len(r["designs"]) >= 1
    for d in r["designs"]:
        scene = layout(c, d)
        for k in d["plant"]:
            failure = simulate(c, d, scene, k + "-01")
            assert (failure["lost_gpus"] > 0) == (policy == "N")
        report = reconcile(json.loads(export(c, r, d, scene, "json")))
        assert report["passed"], [x for x in report["checks"] if not x["pass"]]


def test_independent_reconciliation_detects_corruption():
    c = parse(RAW)
    r = solve(c)
    d = r["designs"][0]
    data = json.loads(export(c, r, d, layout(c, d), "json"))
    for path in (
        ("costs", "compute"),
        ("plant", "generator", "count"),
        ("annual_kwh",),
        ("capex",),
        ("peak_kw",),
    ):
        changed = deepcopy(data)
        node = changed["result"]["designs"][0]
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] += 1
        assert not reconcile(changed)["passed"]
    data["scene"]["boxes"].pop()
    assert not reconcile(data)["passed"]


def test_cost_scope_and_power_factor():
    c = parse(RAW)
    d = solve(c)["designs"][0]
    assert set(d["costs"]) == {
        "land",
        "compute",
        "network",
        "owner_allowance",
        "construction_with_plant",
    }
    assert d["costs"]["construction_with_plant"] == 960577344
    assert d["cost_range"]["capex_low"] == 2335215176
    assert d["capex"] == 2455287344
    assert d["plant"]["ups"]["unit_kw"] == 1140
    assert d["plant"]["transformer"]["unit_kw"] == 2375
    assert d["plant"]["cooler"]["unit_kw"] == 1600
    assert (
        solve(parse(RAW.replace("3000000000 USD", "2400000000 USD")))["status"]
        == "INFEASIBLE"
    )
    lower_pf = parse(RAW.replace("0.95", "0.7"))
    assert solve(lower_pf)["designs"][0]["plant"]["generator"]["unit_kw"] == 2625
    assert abs(d["electricity"] - 37148769.9873) < 0.01


@pytest.mark.parametrize(
    "a,b",
    [
        ("installation: 0", "installation: 0.1"),
        ("contingency: 0", "contingency: 0.01"),
        ("build_usd_m2: 0", "build_usd_m2: 1"),
        ("0.95", "1.2"),
        ("0.8", "0.0"),
        ("switch_usd: 30000", "switch_usd: 0"),
    ],
)
def test_invalid_inputs(a, b):
    with pytest.raises(ValueError):
        parse(RAW.replace(a, b))


def test_api_support():
    client = TestClient(app)
    response = client.post("/api/run", json={"yaml": RAW}).json()
    assert response["audit"]["passed"]
    assert response["scene"]["boxes"][-1]["usd"] is None
    assert response["scene"]["boxes"][-1]["kw"] == 1600
    assert client.post("/api/export/pdf", json={"yaml": RAW}).content.startswith(
        b"%PDF"
    )
