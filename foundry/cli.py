import argparse
import json
import sys
from pathlib import Path

from .config import Config, dump, parse
from .engine import solve
from .layout import layout, simulate
from .report import export


def run() -> int:
    p = argparse.ArgumentParser(prog="foundry")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("schema")
    sub.add_parser("init").add_argument("path", nargs="?", default="facility.yaml")
    for cmd in (
        "validate",
        "calculate",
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
        if cmd in ("simulate", "export", "report"):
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
        show({k: result[k] for k in ("status", "hash", "rejected")})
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
