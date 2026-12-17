import io
import json
from itertools import combinations
from pathlib import Path

import pytest
import trimesh
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from foundry import Config, dump, evaluate, layout, parse, simulate, solve
from foundry.api import app
from foundry.catalog import RACKS
from foundry.engine import bank
from foundry.layout import validate


def example(key):
    return Path(f"examples/{key}.yaml").read_text()


def project(key="cluster", **changes):
    return Config.model_validate(parse(example(key)).model_dump() | changes)


@pytest.mark.parametrize(
    "change",
    [
        {"width_m": -1},
        {"grid_kw": "100 kWh"},
        {"grid_kw": True},
        {"budget_usd": "4 MW"},
        {"utilization": 0},
        {"pue": 1.01},
        {"name": ""},
        {"extra": True},
        {"version": "1.1"},
        {"target_gpus": True},
        {"delta_c": 0},
    ],
)
def test_invalid(change):
    with pytest.raises(ValueError):
        project(**change)


def test_yaml():
    c = project()
    assert c.digest() == project(grid_kw="1 MW").digest() == parse(dump(c)).digest()
    assert solve(c) == solve(c)
    for invalid in [
        "name: duplicate",
        "other: &x [*x]",
        "other: !!python/object:object {}",
    ]:
        with pytest.raises(ValueError):
            parse(example("cluster") + invalid)


@pytest.mark.parametrize(
    "name,key",
    [
        ("cooling", "cooling_limit_kw"),
        ("budget", "budget_usd"),
        ("power", "grid_kw"),
        ("compatibility", "requires"),
        ("land", "width_m"),
    ],
)
def test_infeasible(name, key):
    a = solve(project(name))
    assert a["status"] == "INFEASIBLE" and key in a["rejected"][0]["violations"][0]
    assert not a["designs"]


def test_bounds():
    c = project("campus")
    assert c.grid_kw / c.pue == 80000
    assert solve(c, timeout=0)["status"] == "TIMEOUT"
    assert solve(project(target_gpus=200000))["status"] == "INFEASIBLE"
    one = project(pue=1000 / 775.5, utilization=1)
    assert evaluate(one, "modular", 8)["annual_kwh"] == pytest.approx(8760000)
    assert [bank(5000, 2500, k)["count"] for k in ["N", "N+1", "2N"]] == [2, 3, 4]


@given(st.integers(1, 2048), st.floats(0.01, 1), st.floats(0, 2))
def test_energy(n, u, price):
    c = Config(
        version="1.0",
        name="a",
        grid_kw=1,
        budget_usd=1,
        target_gpus=1,
        utilization=u,
        usd_kwh=price,
    )
    d = evaluate(c, "modular", n)
    assert d["peak_kw"] >= d["it_kw"] and d["average_kw"] <= d["peak_kw"]
    assert d["annual_kwh"] * price == d["electricity"]
    assert (
        evaluate(c.model_copy(update={"usd_kwh": price + 1}), "modular", n)["opex"]
        >= d["opex"]
    )
    assert d["thermal"]["air_kw"] + d["thermal"]["liquid_kw"] == pytest.approx(
        d["it_kw"]
    )


@pytest.mark.parametrize("name", ["campus", "enterprise", "cluster"])
def test_layout_and_feasibility(name):
    c = project(name)
    result = solve(c)
    assert result["designs"]
    for d in result["designs"]:
        scene = layout(c, d)
        boxes = scene["boxes"]
        assert sum(b.get("gpus", 0) for b in boxes) == d["gpus"] >= c.target_gpus
        assert (
            sum(b["kw"] for b in boxes if b["kind"] in ("rack", "leaf", "spine"))
            * c.pue
            == d["peak_kw"]
            <= c.grid_kw
        )
        assert d["it_kw"] <= c.cooling_limit_kw
        assert all(v["usable_kw"] >= v["load_kw"] for v in d["plant"].values())
        assert sum(d["costs"].values()) <= c.budget_usd
        assert all(
            0 <= b["x"] <= c.width_m - b["w"]
            and 0 <= b["z"] <= scene["reserve_start"] - b["d"]
            for b in boxes
        )
        assert all(
            a["x"] + a["w"] <= b["x"]
            or b["x"] + b["w"] <= a["x"]
            or a["z"] + a["d"] <= b["z"]
            or b["z"] + b["d"] <= a["z"]
            for a, b in combinations(boxes, 2)
        )
        assert all(len(b["downstream"]) <= 64 for b in boxes if b["kind"] == "spine")


def test_exhaustive():
    c = project(cooling="direct_to_chip", target_gpus=65)
    feasible = [
        x
        for k in RACKS
        for n in range(1, 20)
        if not (x := evaluate(c, k, n))["violations"]
    ]
    a = solve(c)
    expected = sorted(
        [d["gpus"], d["capex"], d["electricity"]]
        for d in feasible
        if not any(
            o != d
            and o["gpus"] >= d["gpus"]
            and o["capex"] <= d["capex"]
            and o["annual_kwh"] <= d["annual_kwh"]
            for o in feasible
        )
    )
    assert sorted(a["frontier"]) == expected
    assert a["designs"][0]["capex"] == min(d["capex"] for d in feasible)
    assert max(d["gpus"] for d in a["designs"]) == max(d["gpus"] for d in feasible)


def test_collision():
    b = dict(id="a", x=0, z=0, w=2, d=1)
    with pytest.raises(ValueError, match="Collision"):
        validate([b, b | dict(id="b")], 5, 5)
    with pytest.raises(ValueError, match="Outside"):
        validate([b], 1, 1)


def test_failures():
    for policy in ["N", "N+1", "2N"]:
        c = project(redundancy=policy)
        d = solve(c)["designs"][0]
        s = layout(c, d)
        for unit in d["plant"]:
            assert simulate(c, d, s, unit + "-01")["lost_gpus"] == (
                256 if policy == "N" else 0
            )
        assert simulate(c, d, s, "leaf-01")["lost_gpus"] == 256
        assert simulate(c, d, s, "spine-01")["lost_gpus"] == 0
        with pytest.raises(ValueError):
            simulate(c, d, s, "bad")


def test_api():
    client = TestClient(app)
    body = {"yaml": example("cluster")}
    r = client.post("/api/run", json=body).json()
    assert r["hash"] == project().digest()
    assert r["designs"][0]["peak_kw"] == 489.375
    assert client.post("/api/run", json={"yaml": "{}"}).status_code == 422
    assert client.post("/api/run", json=body | {"design": "wrong"}).status_code == 422
    for fmt in ("pdf", "csv", "json", "yaml", "glb"):
        response = client.post("/api/export/" + fmt, json=body)
        assert response.status_code == 200
        data = response.content
        if fmt == "pdf":
            assert data.startswith(b"%PDF")
        if fmt == "csv":
            assert b"design.peak_kw,489.375" in data
        if fmt == "json":
            assert json.loads(data)["scene"] == r["scene"]
        if fmt == "yaml":
            assert parse(data.decode()) == project()
        if fmt == "glb":
            assert len(trimesh.load(io.BytesIO(data), file_type="glb").geometry) == 18


def test_campus_golden():
    c = project("campus")
    a = solve(c)
    base, efficient, largest, _ = a["designs"]
    assert base["capex"] == 576636720
    assert base["it_kw"] == 313 * 96 + 14 * 1.5
    assert base["annual_kwh"] == pytest.approx(292240170)
    assert efficient["annual_kwh"] < base["annual_kwh"]
    assert largest["gpus"] == 783 * 72
    assert largest["peak_kw"] == 99886.875
    assert (784 * 102 + 29 * 1.5) * 1.25 > 100000
    assert simulate(c, largest, layout(c, largest), "leaf-01")["lost_gpus"] == 2304
    assert c.digest() == parse(dump(c)).digest()


def test_default_roundtrip():
    c = Config(
        version="1.0",
        name="Minimal",
        grid_kw=5000,
        budget_usd=50000000,
        target_gpus=100,
    )
    assert parse(dump(c)).digest() == c.digest()
    assert (
        Config.model_json_schema()["properties"]["grid_kw"]["anyOf"][0]["maximum"]
        == 1e9
    )


def test_cli_comparison_invalid_json_shape(tmp_path, monkeypatch, capsys):
    from foundry.cli import main

    invalid = tmp_path / "invalid.json"
    invalid.write_text("[]")
    monkeypatch.setattr(
        "sys.argv", ["foundry", "compare", str(invalid), "examples/campus.yaml"]
    )
    with pytest.raises(SystemExit) as status:
        main()
    assert status.value.code == 1
    assert "Expected a JSON object" in capsys.readouterr().err


def test_cli_matches_sdk(monkeypatch, capsys):
    from foundry.cli import run

    monkeypatch.setattr("sys.argv", ["foundry", "calculate", "examples/campus.yaml"])
    assert run() == 0
    assert json.loads(capsys.readouterr().out) == solve(project("campus"))["designs"][0]
    monkeypatch.setattr("sys.argv", ["foundry", "validate", "examples/budget.yaml"])
    assert run() == 2
    assert json.loads(capsys.readouterr().out)["status"] == "INFEASIBLE"
