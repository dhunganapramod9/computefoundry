import json
import runpy
import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from foundry import Config, dump, parse, solve
from foundry.api import app
from foundry.cli import run

RAW = Path("examples/phased.yaml").read_text()


def scenarios(raw=RAW):
    return solve(parse(raw))["designs"][0]["commissioning"]["scenarios"]


def test_staged_service():
    c = parse(RAW)
    assert parse(dump(c)).digest() == c.digest()
    before, staged, earlier, both = scenarios()
    assert [s["sustained"] for s in (before, staged, earlier, both)] == [
        "2027-09-04",
        "2027-07-14",
        "2027-09-04",
        "2027-07-10",
    ]
    assert [s["days_gained"] for s in (before, staged, earlier, both)] == [0, 52, 0, 56]
    assert before["block_gpu_hours"] == (52 * 3 + 58 * 7) * 256 * 24
    assert staged["block_gpu_hours"] - before["block_gpu_hours"] == 52 * 256 * 24
    assert before["milestones"] == staged["milestones"]
    assert before["milestones"][1]["first_rack"] == 33
    for scenario, count, power, switches, deficit in [
        (before, 31, 1849.42, 96, 50.42),
        (staged, 32, 1831.78, 64, 0),
    ]:
        row = next(t for t in scenario["timeline"] if t["start"] == "2027-07-14")
        assert (
            row["operational_racks"],
            row["peak_kw"],
            row["switches"],
            row["target_deficit_kw"],
        ) == (count, power, switches, deficit)
        assert row["blocks"] == count // 8
        assert row["min_pu"] >= 0.95 and row["max_loading_pct"] < 100
        assert bool(row["blockers"]) == (count < 32)


def test_partial_outage_resets_only_shed_racks():
    s = scenarios(
        RAW.replace(
            '    - {date: "2027-09-01", kw: 3500}',
            """    - {date: "2027-09-01", kw: 3500}
    - {date: "2027-09-06", kw: 1850}
    - {date: "2027-09-08", kw: 3500}""",
        )
    )[0]
    assert s["first"] == "2027-09-04" and s["sustained"] == "2027-09-11"
    rows = {t["start"]: t for t in s["timeline"]}
    assert rows["2027-09-08"]["operational_racks"] == 31
    assert rows["2027-09-08"]["energized_racks"] == 59
    assert rows["2027-09-11"]["operational_racks"] == 59


def test_exclusive_horizon_and_reserve():
    exact = RAW.replace("2027-11-01", "2027-09-18")
    assert scenarios(exact)[0]["status"] == "READY"
    miss = scenarios(exact.replace("2027-09-18", "2027-09-17"))[0]
    assert miss["status"] == "SHORTFALL" and miss["first"] and miss["sustained"] is None
    assert (
        scenarios(RAW.replace("reserve_kw: 0", "reserve_kw: 18.22"))[1]["days_gained"]
        == 52
    )
    assert (
        scenarios(RAW.replace("reserve_kw: 0", "reserve_kw: 18.221"))[1]["days_gained"]
        == 0
    )


def test_daily_oracle():
    result = runpy.run_path("benchmarks/commissioning.py")["check"]()
    assert result["days"] == 3612
    assert not any(result["metrics"]["event"].values())


def test_unknown_flow(monkeypatch):
    monkeypatch.setattr(
        "foundry.commissioning.load_flow", lambda *args: dict(converged=False)
    )
    for result in scenarios():
        assert result["status"] == "UNKNOWN"
        assert result["block_gpu_hours"] is None
        assert result["timeline"] == []


@pytest.mark.parametrize(
    "old,new",
    [
        ("power_task: Electrical", "power_task: Missing"),
        ("tested: Cold checks A", "tested: Order B"),
        ("installed: Install A", "installed: Delivery A"),
        ("kw: 1850", "kw: 3501"),
        ("kw: 1850", "kw: -1"),
        ("2027-07-01", "2027-01-04"),
        ("2027-07-01", "2027-02-29"),
        ('date: "2027-01-04"', 'date: "2027-01-05"'),
        ("2027-11-01", "2027-01-11"),
        ("name: Stage leaves", "name: Baseline"),
        ("Transformer delivery: 130", "Unknown: 12"),
        ("racks: 27", "racks: 26"),
        ("required_blocks: 4", "required_blocks: 8"),
        ("fabric: eight_rail", "fabric: single"),
        ("acceptance_days: 3", "acceptance_days: -1"),
    ],
)
def test_invalid_handover(old, new):
    with pytest.raises(ValueError):
        parse(RAW.replace(old, new))


def test_unknown_tasks_do_not_silently_reorder_batches():
    data = parse(RAW).model_dump()
    data["plan"]["tasks"]["Cold checks A"]["days"] = 64
    s = solve(Config.model_validate(data))["designs"][0]["commissioning"]["scenarios"][
        0
    ]
    assert s["milestones"][1]["tested"] < s["milestones"][0]["tested"]
    assert s["first"] == "2027-09-08"


def test_cli_shortfall_and_api(monkeypatch, tmp_path, capsys):
    raw = RAW.replace("kw: 3500", "kw: 1850")
    path = tmp_path / "short.yaml"
    path.write_text(raw)
    monkeypatch.setattr(sys, "argv", ["foundry", "commission", str(path)])
    assert run() == 2
    result = json.loads(capsys.readouterr().out)
    assert result["scenarios"][0]["status"] == "SHORTFALL"
    assert result["scenarios"][1]["days_gained"] is None
    client = TestClient(app)
    report = client.post("/api/export/json", json={"yaml": raw}).json()
    assert (
        report["result"]["designs"][0]["commissioning"]["scenarios"]
        == result["scenarios"]
    )
    assert report["result"]["hash"] == result["hash"]
    for s in result["scenarios"]:
        cursor = "2027-01-04"
        for t in s["timeline"]:
            assert cursor == t["start"]
            cursor = t["finish"]
            assert (
                t["days"]
                == (date.fromisoformat(cursor) - date.fromisoformat(t["start"])).days
                > 0
            )
        assert cursor == result["until"]


def test_baseline_audit_detects_tampering():
    from foundry.audit import reconcile

    payload = TestClient(app).post("/api/export/json", json={"yaml": RAW}).json()
    assert reconcile(payload)["passed"]
    report = payload["result"]["designs"][0]["commissioning"]
    assert report["earliest_scenarios"] == ["Both changes"]
    baseline = report["scenarios"][0]
    for record, key in [
        (baseline, "sustained"),
        (baseline, "block_gpu_hours"),
        (baseline["timeline"][-1], "blocks"),
        (baseline["timeline"][-1], "peak_kw"),
        (baseline["timeline"][0], "days"),
    ]:
        value = record[key]
        record[key] = "2027-09-01" if isinstance(value, str) else value + 1
        assert not reconcile(payload)["passed"]
        record[key] = value


def test_construction_deadline_excludes_alternative():
    raw = RAW.replace(
        "Both changes, switch_policy: staged, task_days: {Transformer delivery: 130}",
        "Both changes, switch_policy: staged, task_days: {Transformer delivery: 130, Delivery B: 230}",
    )
    report = solve(parse(raw))["designs"][0]["commissioning"]
    assert report["scenarios"][-1]["days_gained"] == 56
    assert report["scenarios"][-1]["construction_slack_days"] < 0
    assert report["earliest_scenarios"] == ["Stage leaves"]


def test_validate_reports_baseline_separately(monkeypatch, tmp_path, capsys):
    path = tmp_path / "short.yaml"
    path.write_text(RAW.replace("kw: 3500", "kw: 1850"))
    monkeypatch.setattr(sys, "argv", ["foundry", "validate", str(path)])
    assert run() == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "OPTIMAL"
    assert list(result["baseline_service"].values()) == ["SHORTFALL"]
