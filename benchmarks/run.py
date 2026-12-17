"""Run from the repository root after installing the Python package."""

from pathlib import Path
from statistics import median
from time import perf_counter

from foundry import layout, parse, solve

for case in ("cluster", "enterprise", "campus"):
    c = parse(Path(f"examples/{case}.yaml").read_text())
    timings = []
    for _ in range(11):
        start = perf_counter()
        result = solve(c)
        mid = perf_counter()
        d = max(result["designs"], key=lambda x: x["gpus"])
        scene = layout(c, d)
        timings.append(((mid - start) * 1000, (perf_counter() - mid) * 1000))
    print(
        case,
        result["checked"],
        d["id"],
        len(scene["boxes"]),
        [round(median(t), 2) for t in zip(*timings[1:], strict=True)],
    )
