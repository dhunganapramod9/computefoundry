import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from foundry import Config, dump, layout, parse, simulate, solve
from foundry.api import app
from foundry.equipment import SERVERS, Revision, load_records
from foundry.ingest import extract, inspect_document
from foundry.report import export

H100 = "dgx-h100@2026-10-17"
H200 = "dgx-h200@2026-10-17"
B200 = "dgx-b200@2026-10-17"
B300 = "dgx-b300@2026-11-10"
RAW = Path("examples/dgx.yaml").read_text()


def study(**changes):
    return Config.model_validate(parse(RAW).model_dump() | changes)


@pytest.mark.parametrize(
    "key,w,gb,u",
    [
        (H100, 10200, 640, 8),
        (H200, 10200, 1128, 8),
        (B200, 14300, 1440, 10),
        (B300, 15000, 2304, 10),
    ],
)
def test_records(key, w, gb, u):
    r = SERVERS[key]
    assert (r.spec.system_max_w, r.spec.memory_gb, r.spec.rack_u) == (w, gb, u)
    assert r.evidence()["price_usd"] is None
    assert r.key == key
    assert r.spec.gpus == 8
    assert len(r.evidence()["record_sha256"]) == 64


def test_catalog_study():
    c = study()
    result = solve(c)
    d = result["designs"][0]
    assert d["profile"] == H200 and d["gpus"] == 1024
    assert d["servers"] == 128 and d["memory_gb"] == 128 * 1128
    assert d["peak_kw"] == pytest.approx((128 * 10.2 + 5 * 1.5) * 1.25)
    assert d["costs"]["compute"] == 1200000 * 32
    assert result["rejected"] == [
        {"profile": H100, "violations": ["gpu_memory_gb: short by 20"]}
    ]
    scene = layout(c, d)
    assert scene["boxes"][0]["kw"] == 40.8
    assert simulate(c, d, scene, "leaf-01")["lost_gpus"] == 1024
    assert simulate(c, d, scene, "transformer-01")["lost_gpus"] == 0
    data = json.loads(export(c, result, d, scene, "json"))
    assert data["result"]["designs"][0]["server_record"] == SERVERS[H200].evidence()
    assert b"design.server_record.pdf_sha256" in export(c, result, d, scene, "csv")
    assert export(c, result, d, scene, "pdf").startswith(b"%PDF")


def test_revision_order_and_legacy_hash():
    c = study()
    reversed_c = study(rack_prices_usd=dict(reversed(c.rack_prices_usd.items())))
    assert c.digest() == reversed_c.digest() == parse(dump(c)).digest()
    assert solve(c)["designs"] == solve(reversed_c)["designs"]
    assert (
        parse(Path("examples/campus.yaml").read_text()).digest()
        == "f0c566d7735038841bc05ab6cd21e3593a382ff206fc170c3b7d2eb58874f930"
    )


@pytest.mark.parametrize(
    "prices",
    [{}, {"unknown": 1}, {H200: 0}, {H100: -1}, {H200: "100 kW"}, {H100: float("nan")}],
)
def test_requires_explicit_prices(prices):
    with pytest.raises(ValueError):
        study(rack_prices_usd=prices)


@pytest.mark.parametrize(
    "override,violation",
    [
        ({"servers_per_rack": 5}, "rack_u"),
        ({"cooling": "direct_to_chip"}, "requires air"),
        ({"rack_limit_kw": 57.19}, "rack_limit_kw"),
        ({"min_gpu_memory_gb": 181}, "gpu_memory_gb"),
    ],
)
def test_catalog_constraints(override, violation):
    result = solve(study(rack_prices_usd={B200: 1600000}, **override))
    assert (
        result["status"] == "INFEASIBLE"
        and violation in result["rejected"][0]["violations"][0]
    )


def test_configurable_cost_and_boundary():
    c = study(
        rack_prices_usd={B200: 500000, H200: 1600000},
        rack_limit_kw=57.2,
        min_gpu_memory_gb=180,
    )
    d = solve(c)["designs"][0]
    assert d["profile"] == B200 and d["gpu_memory_gb"] == 180
    assert d["margins"]["rack_limit_kw"] == 0
    assert d["margins"]["rack_u"] == 2


def test_revisions(tmp_path):
    base = SERVERS[H100].model_dump(mode="json")
    for date in ("2026-10-17", "2026-12-01"):
        (tmp_path / f"dgx-h100@{date}.json").write_text(
            json.dumps(base | dict(published=date))
        )
    assert len(load_records(tmp_path)) == 2
    (tmp_path / "invalid.json").write_text(json.dumps(base))
    with pytest.raises(ValueError, match="revision"):
        load_records(tmp_path)
    for change in [
        dict(published="2099-01-01"),
        dict(html_sha256=""),
        dict(spec=base["spec"] | {"height_mm": 700}),
    ]:
        with pytest.raises(ValueError):
            Revision.model_validate_json(json.dumps(base | change))


# Synthetic fragments exercise layout recognition without distributing vendor pages.
ROWS = [
    "8 x NVIDIA H100 GPUs that provide 640 GB total",
    "Form Factor 8U Rackmount",
    'Height 14" (356 mm)',
    'Width 19" (482.3 mm)',
    'Depth 35.3" (897.1 mm)',
    "200-240 volts AC 10200 W max.",
    "Power supply 6 x 3.3 kW",
]


def test_offline_html(tmp_path):
    path = tmp_path / "guide.html"
    raw = (
        "<table>"
        + "".join("<tr><td>" + row + "</td></tr>" for row in ROWS)
        + "</table>"
    )
    path.write_text(raw)
    assert inspect_document(path, "H100")["changes"] == {}
    path.write_text(raw.replace("10200 W", "11 kW"))
    candidate = inspect_document(path, "H100")
    assert candidate["changes"] == {"system_max_w": [10200, 11000]}
    assert candidate["status"] == "review required"
    assert SERVERS[H100].spec.system_max_w == 10200
    with pytest.raises(ValueError, match="conflicting power"):
        extract(ROWS + [ROWS[5].replace("10200", "10900")], "H100")
    with pytest.raises(ValueError, match="missing"):
        extract(ROWS[:5], "H100")


def test_pdf_adapter(tmp_path, monkeypatch):
    def run(args, **kwargs):
        assert args[0] == "pdftotext" and kwargs["timeout"] > 0
        return subprocess.CompletedProcess(args, 0, stdout=("\f".join(ROWS)).encode())

    path = tmp_path / "guide.pdf"
    path.write_bytes(b"%PDF")
    monkeypatch.setattr(subprocess, "run", run)
    result = inspect_document(path, "H100")
    assert result["pdf_pages"]["power"] == [6]
    assert result["changes"] == {}


def test_api_evidence():
    client = TestClient(app)
    records = client.get("/api/library").json()["catalog"]["servers"]
    response = client.post("/api/run", json={"yaml": RAW}).json()
    assert response["designs"][0]["server_record"] == records[H200]
    assert (
        client.post(
            "/api/run", json={"yaml": RAW.replace(H100, "untracked")}
        ).status_code
        == 422
    )


def test_pair_review_never_overwrites_pinned_records(tmp_path, monkeypatch):
    from foundry.ingest import review_pair

    def extracted(path, model):
        spec = SERVERS[H100].spec.model_dump()
        if path.name == "bad.pdf":
            spec["system_max_w"] = 10900
        return dict(
            spec=spec,
            sha256="a" * 64,
            pdf_pages={"gpu": [10], "power": [11], "rack_u": [11]},
            compared_to=H100,
            changes={},
        )

    monkeypatch.setattr("foundry.ingest.inspect_document", extracted)
    html = tmp_path / "guide.html"
    pdf = tmp_path / "guide.pdf"
    args = ("H100", "2026-10-17", "2026-12-18")
    a = review_pair(html, pdf, *args)
    assert a["status"] == "conflict with pinned revision"
    assert a["candidate"]["pdf_sha256"] != SERVERS[H100].pdf_sha256
    assert (
        review_pair(html, pdf, "H100", "2026-12-01", "2026-12-18")["status"]
        == "new revision"
    )
    with pytest.raises(ValueError, match="disagree"):
        review_pair(html, tmp_path / "bad.pdf", *args)
