"""Compare the H100 compute calculation and support-load gap to NVIDIA's published design."""

import json
from pathlib import Path

from foundry import Config, evaluate, parse


def compare() -> dict:
    raw = Path(__file__).resolve().parents[1] / "examples" / "texas.yaml"
    base = parse(raw.read_text()).model_dump()
    # Disable any residual load to expose the difference from a full deployment.
    base["support"]["other_it_kw"] = 0
    key = "dgx-h100@2026-10-17"
    checks = []
    for servers, racks, kw in [(1, 32, 10.2), (2, 16, 20.4), (4, 8, 40.8)]:
        c = Config.model_validate(
            base | {"target_gpus": 256, "servers_per_rack": servers}
        )
        d = evaluate(c, key, racks)
        checks.append(
            {
                "servers_per_rack": servers,
                "racks": racks,
                "kw_per_rack": d["rack_kw"],
                "compute_kw": d["compute_kw"],
                "matches_table_2": d["rack_kw"] == kw
                and d["compute_kw"] == 326.4
                and d["gpus"] == 256,
            }
        )
    # Use one server per rack to avoid rounding 127 hosts up to 128.
    c = Config.model_validate(base | {"target_gpus": 1016, "servers_per_rack": 1})
    model = evaluate(c, key, 127)
    # Independent subtotals, W and BTU/h, from NVIDIA's 127-node component table.
    peak_w = sum([1295400, 21600, 4400, 3000, 82560, 27520, 6560, 1080])
    heat_btu_h = sum([4420088, 73702, 15013, 10236, 281706, 93902, 22384, 3685])
    return {
        "source": "https://docs.nvidia.com/dgx-superpod/design-guides/dgx-superpod-data-center-design-h100/latest/planning.html",
        "density_checks": checks,
        "published_peak_w": peak_w,
        "published_heat_btu_h": heat_btu_h,
        "heat_from_reference_w_btu_h": round(peak_w * 3600 / 1055.05585262, 3),
        "modeled_compute_w": round(model["compute_kw"] * 1000),
        "modeled_total_w": round(model["it_kw"] * 1000),
        "unmodeled_w": peak_w - round(model["it_kw"] * 1000),
        "shortfall_percent": round(100 * (1 - model["it_kw"] * 1000 / peak_w), 3),
        "limitation": "The modeled single-link Ethernet network omits the reference storage, management and multi-fabric configuration. This gap is workload-specific.",
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
