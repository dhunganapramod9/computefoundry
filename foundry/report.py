import csv
import io
import json

import trimesh
from fpdf import FPDF

from .catalog import catalog
from .config import Config, dump
from .support import EVIDENCE


def export(c: Config, result: dict, d: dict, scene: dict, fmt: str) -> bytes:
    if fmt == "yaml":
        return dump(c).encode()
    if fmt == "json":
        return json.dumps(
            dict(result=result, selected=d["id"], scene=scene, catalog=catalog()),
            indent=2,
            allow_nan=False,
        ).encode()
    if fmt == "glb":
        model = trimesh.Scene()
        for a in scene["floors"] + scene["boxes"]:
            mesh = trimesh.creation.box([a["w"], a["h"], a["d"]])
            mesh.apply_translation(
                [
                    a["x"] + a["w"] / 2,
                    a["h"] / 2 if "kind" in a else -0.05,
                    a["z"] + a["d"] / 2,
                ]
            )
            model.add_geometry(mesh, node_name=a["id"])
        return bytes(model.export(file_type="glb"))

    def flatten(data: dict, prefix: str = ""):
        for key, value in data.items():
            if isinstance(value, dict):
                yield from flatten(value, prefix + key + ".")
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                for i, row in enumerate(value):
                    yield from flatten(row, f"{prefix}{key}.{i}.")
            else:
                yield prefix + key, value

    rows = list(
        flatten(
            dict(
                model=result["model"],
                hash=result["hash"],
                inputs=c.model_dump(),
                design=d,
                cable_m=scene["cable_m"],
                support_sources=EVIDENCE if c.support else {},
            )
        )
    )
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["field", "value"])
        for k, v in rows:
            writer.writerow(
                [
                    k,
                    "'" + v
                    if isinstance(v, str)
                    and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v,
                ]
            )
        return buf.getvalue().encode()
    if fmt != "pdf":
        raise ValueError("Unsupported format")
    pdf = FPDF()
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(
        0, 12, "ComputeFoundry   /   Feasibility study", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_font("Courier", size=9)
    pdf.multi_cell(
        0,
        6,
        "PRELIMINARY | Check support_basis and cost assumptions. Qualified review required.\nPeak = IT x PUE. Constant PUE, pooled reserves, fixed layout. No CFD, electrical protection study or resource leveling. See docs/engineering-assumptions.md.\nSource: ComputeFoundry catalog "
        + result["model"],
        new_x="LMARGIN",
    )
    if "commissioning" in d:
        handover = d["commissioning"]
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(
            0, 10, "Commissioning / modeled service", new_x="LMARGIN", new_y="NEXT"
        )
        pdf.set_font("Courier", size=9)
        pdf.multi_cell(
            0,
            5,
            f"{handover['required_blocks']} x {handover['block_gpus']} GPUs for {handover['sustain_days']} consecutive days. End exclusive {handover['until']}.\nFinal sizing and phased service are separate checks. See JSON or CSV for all events.",
            new_x="LMARGIN",
        )
        for scenario in handover["scenarios"]:
            line = f"{scenario['name']} / {scenario['status']} / first {scenario['first'] or '-'} / sustained {scenario['sustained'] or '-'} / block GPU-hours {scenario['block_gpu_hours']}"
            pdf.multi_cell(
                0, 5, line.encode("latin1", "replace").decode("latin1"), new_x="LMARGIN"
            )
        pdf.ln(4)
    for k, v in rows:
        if k.startswith("design.commissioning.scenarios.") and ".timeline." in k:
            continue
        pdf.multi_cell(
            0,
            5,
            f"{k:<40} {v}".replace("–", "-")
            .encode("latin1", "replace")
            .decode("latin1"),
            new_x="LMARGIN",
        )
    return bytes(pdf.output())
