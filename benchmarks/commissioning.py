"""Daily integer-watt reference for the synthetic 59-rack phased fixture only."""

import json
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter

from foundry import Config, parse, solve

# Temporary grid watts, policy, acceptance days, additional releases.
CASES = {
    "baseline": (1850000, "full", 3, {}),
    "staged": (1850000, "staged", 3, {}),
    "boundary": (1900420, "full", 3, {}),
    "one watt short": (1900419, "full", 3, {}),
    "zero test": (1850000, "staged", 0, {}),
    "permanent limit": (1850000, "full", 3, {"2027-09-01": 1850000}),
    "late release": (0, "full", 3, {"2027-09-01": 0, "2027-10-20": 3500000}),
    "no release": (0, "full", 3, {"2027-09-01": 0}),
    # Stress cases with interrupted test credit and service.
    "during acceptance": (
        1850000,
        "staged",
        3,
        {"2027-07-13": 0, "2027-07-14": 1850000},
    ),
    "shed suffix": (2000000, "full", 5, {"2027-07-19": 1850000, "2027-07-21": 2000000}),
    "coincident completion": (
        1850000,
        "staged",
        3,
        {"2027-07-14": 0, "2027-07-18": 1850000},
    ),
    "repeat cuts": (
        2000000,
        "full",
        7,
        {
            "2027-07-20": 0,
            "2027-07-22": 3500000,
            "2027-07-28": 1000000,
            "2027-08-03": 2100000,
        },
    ),
}
START = date(2027, 1, 4)
END = date(2027, 11, 1)
DAYS = (END - START).days


def daily(
    releases: dict[str, int], policy: str, acceptance: int
) -> dict[str, list[int]]:
    """Enumerate every rack count every day. Count prior uninterrupted days per rack."""
    credit = [0] * 59
    actual = []
    final = []
    resized = []
    ramp = []
    no_test = []
    for i in range(DAYS):
        day = (START + timedelta(days=i)).isoformat()
        watts = releases[max(k for k in releases if k <= day)]
        # Independently derived milestones, including three transformer installs.
        # Electrical finishes day 15 + 150 + 20 + 3. B finishes day 40 + 1 + 172 + 9 + 4.
        available = 0 if i < 188 else 32 if i < 226 else 59
        feasible = 0
        local = 0
        for n in range(1, available + 1):
            switches = 32 + 8 * ((n + 7) // 8)
            fixed = 50000 + n * 40800
            if 5 * (fixed + switches * 1716) <= 4 * watts:
                local = n
            if 5 * (fixed + (96 if policy == "full" else switches) * 1716) <= 4 * watts:
                feasible = n
        active = 0
        for rack in range(59):
            if rack < feasible:
                active += credit[rack] >= acceptance
                credit[rack] += 1
            else:
                credit[rack] = 0
        actual.append(active)
        # Simplified comparators deliberately omit individual rack test history.
        no_test.append(feasible)
        resized.append(local)
        final.append(59 if available == 59 and watts >= 3277420 else 0)
        ramp.append(min(available, watts * 59 // 3277420))
    return {
        "daily": actual,
        "phase_resize": resized,
        "without_acceptance": no_test,
        "resize_with_acceptance": [
            min(resized[i - acceptance : i + 1]) if i >= acceptance else 0
            for i in range(DAYS)
        ],
        "final_only": final,
        "linear_mw": ramp,
    }


def check() -> dict:
    data = parse(Path("examples/phased.yaml").read_text()).model_dump()
    totals = {
        name: dict(
            false_ready_days=0, missed_ready_days=0, absolute_block_hours_error=0
        )
        for name in (
            "event",
            "phase_resize",
            "final_only",
            "linear_mw",
            "without_acceptance",
            "resize_with_acceptance",
        )
    }
    cases = []
    elapsed = 0.0
    for name, (temp, policy, test, steps) in CASES.items():
        releases = {"2027-01-04": 0, "2027-07-01": temp, "2027-09-01": 3500000, **steps}
        data["commissioning"].update(
            grid=[dict(date=k, kw=w / 1000) for k, w in sorted(releases.items())],
            switch_policy=policy,
            acceptance_days=test,
            alternatives=[],
        )
        c = Config.model_validate(data)
        start = perf_counter()
        result = solve(c)["designs"][0]["commissioning"]["scenarios"][0]
        elapsed += perf_counter() - start
        counts = daily(releases, policy, test)
        counts["event"] = [
            t["operational_racks"] for t in result["timeline"] for _ in range(t["days"])
        ]
        reference = counts.pop("daily")
        if reference != counts["event"]:
            raise AssertionError(name)
        flags = [n >= 32 for n in reference]
        first = next((i for i, v in enumerate(flags) if v), None)
        sustained = next((i for i in range(DAYS - 13) if all(flags[i : i + 14])), None)
        for key, idx in [("first", first), ("sustained", sustained)]:
            expected = (
                (START + timedelta(days=idx)).isoformat() if idx is not None else None
            )
            if result[key] != expected:
                raise AssertionError((name, key, expected, result[key]))
        if result["block_gpu_hours"] != sum(n // 8 for n in reference) * 256 * 24:
            raise AssertionError(name)
        for model, values in counts.items():
            for got, want in zip(values, reference, strict=True):
                totals[model]["false_ready_days"] += int(got >= 32 > want)
                totals[model]["missed_ready_days"] += int(want >= 32 > got)
                totals[model]["absolute_block_hours_error"] += 24 * abs(
                    got // 8 - want // 8
                )
        cases.append(
            dict(
                case=name,
                first=result["first"],
                sustained=result["sustained"],
                status=result["status"],
                hash=c.digest(),
            )
        )
    return dict(
        days=len(cases) * DAYS, solve_seconds=elapsed, metrics=totals, cases=cases
    )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
