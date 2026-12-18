import argparse
import json
import sys
from pathlib import Path

from .audit import audit_file
from .catalog import catalog
from .config import Config, dump, parse
from .engine import solve
from .equipment import Revision
from .ingest import inspect_document, review_pair
from .layout import layout, simulate
from .report import export


def run() -> int:
    p = argparse.ArgumentParser(prog="foundry")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("schema")
    sub.add_parser("audit", help="Reconcile a US benchmark JSON export").add_argument(
        "path", type=Path
    )
    cat = sub.add_parser("catalog", help="Show records or their JSON Schema")
    cat.add_argument("--schema", action="store_true")
    inspect = sub.add_parser(
        "inspect", help="Extract a review candidate from a local NVIDIA guide"
    )
    inspect.add_argument("path")
    inspect.add_argument(
        "--model", choices=["H100", "H200", "B200", "B300"], required=True
    )
    review = sub.add_parser(
        "review",
        help="Cross-check a local HTML and PDF pair without modifying the catalog",
    )
    review.add_argument("html", type=Path)
    review.add_argument("pdf", type=Path)
    review.add_argument(
        "--model", choices=["H100", "H200", "B200", "B300"], required=True
    )
    review.add_argument("--published", required=True, metavar="YYYY-MM-DD")
    review.add_argument("--retrieved", required=True, metavar="YYYY-MM-DD")
    sub.add_parser("init").add_argument("path", nargs="?", default="facility.yaml")
    for cmd in (
        "validate",
        "calculate",
        "commission",
        "optimize",
        "simulate",
        "export",
        "report",
        "compare",
    ):
        a = sub.add_parser(cmd)
        a.add_argument("path")
        if cmd == "compare":
            a.add_argument("other")
        if cmd == "simulate":
            a.add_argument("--failure", required=True)
        if cmd in ("simulate", "export", "report", "commission"):
            a.add_argument("--design", help="Design ID from optimize")
        if cmd == "export":
            a.add_argument(
                "--format",
                choices=["json", "yaml", "csv", "pdf", "glb"],
                default="json",
            )
        if cmd in ("report", "export"):
            a.add_argument("-o", "--output")
    args = p.parse_args()

    def show(data: object) -> None:
        print(json.dumps(data, indent=2, allow_nan=False))

    if args.cmd == "audit":
        return audit_file(args.path)
    if args.cmd == "review":
        report = review_pair(
            args.html, args.pdf, args.model, args.published, args.retrieved
        )
        show(report)
        return 0 if report["status"] == "matches pinned revision" else 2
    if args.cmd == "catalog":
        show(Revision.model_json_schema() if args.schema else catalog())
        return 0
    if args.cmd == "inspect":
        show(inspect_document(Path(args.path), args.model))
        return 0
    if args.cmd == "schema":
        show(Config.model_json_schema())
        return 0
    if args.cmd == "init":
        with Path(args.path).open("x") as f:
            f.write(
                dump(
                    Config(
                        version="1.0",
                        name="Atlas",
                        grid_kw=100000,
                        budget_usd=2400000000,
                        target_gpus=20000,
                    )
                )
            )
        return 0
    if args.cmd == "compare":

        def read(path: str) -> dict:
            raw = Path(path).read_text()
            if path.endswith(".json"):
                obj = json.loads(raw)
                if not isinstance(obj, dict):
                    raise ValueError("Expected a JSON object for comparison")
                return obj
            return parse(raw).model_dump()

        left, right = read(args.path), read(args.other)
        show(
            {
                k: [left.get(k), right.get(k)]
                for k in sorted(left.keys() | right.keys())
                if left.get(k) != right.get(k)
            }
        )
        return 0
    c = parse(Path(args.path).read_text())
    result = solve(c)
    if args.cmd == "validate":
        summary = {k: result[k] for k in ("status", "hash", "rejected")}
        if c.commissioning and result["designs"]:
            summary["baseline_service"] = {
                d["id"]: d["commissioning"]["scenarios"][0]["status"]
                for d in result["designs"]
            }
            show(summary)
            return 0 if "READY" in summary["baseline_service"].values() else 2
        show(summary)
    elif args.cmd == "optimize" or not result["designs"]:
        show(result)
    else:
        d = next(
            (
                x
                for x in result["designs"]
                if not getattr(args, "design", None) or x["id"] == args.design
            ),
            None,
        )
        if not d:
            raise ValueError("Unknown design ID")
        if args.cmd == "commission":
            if "commissioning" not in d:
                raise ValueError("Add commissioning to the study")
            report = d["commissioning"]
            show(
                dict(
                    model=result["model"], hash=result["hash"], design=d["id"], **report
                )
            )
            return 0 if report["scenarios"][0]["status"] == "READY" else 2
        if args.cmd == "calculate":
            show(d)
            return 0
        scene = layout(c, d)
        if args.cmd == "simulate":
            show(simulate(c, d, scene, args.failure))
        else:
            fmt = "pdf" if args.cmd == "report" else args.format
            data = export(c, result, d, scene, fmt)
            if args.output or args.cmd == "report":
                Path(args.output or "report.pdf").write_bytes(data)
            else:
                sys.stdout.buffer.write(data)
    return 0 if result["designs"] else 2


def main() -> None:
    try:
        sys.exit(run())
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        sys.exit(1)
