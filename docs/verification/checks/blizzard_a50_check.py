"""Verification check for A50 (Feb-Mar 2026 blizzard descriptive).

Re-derives systemwide daily rides from the saved station-day panels
(202602, 202603) and the weekday-matched non-snow baseline means, using the
same snow-day source (results/weather_knyc_daily_2026.json snow_flag) as the
study, and asserts every per-day rides count, baseline mean and ratio in the
committed results/blizzard_2026_descriptive.json matches. Descriptive
computation integrity only; no causal content in the source study either.
Run from the repo root:

    python3 docs/verification/checks/blizzard_a50_check.py
"""
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
W0, W1 = date(2026, 2, 1), date(2026, 3, 15)


def main():
    daily = {}
    for m in ("202602", "202603"):
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for station in d["stations"].values():
            for day, rides in station["days"].items():
                dt = date.fromisoformat(day)
                if W0 <= dt <= W1:
                    daily[day] = daily.get(day, 0) + int(rides["rides"])

    weather = json.load(open(ROOT / "results/weather_knyc_daily_2026.json"))
    snow = {d for d, v in weather["days"].items() if v.get("snow_flag")}

    baseline = {i: [] for i in range(7)}
    for key, val in daily.items():
        d = date.fromisoformat(key)
        if key not in snow:
            baseline[d.weekday()].append(val)
    baseline_mean = {k: sum(v) / len(v) for k, v in baseline.items() if v}

    o = json.load(open(ROOT / "results/blizzard_2026_descriptive.json"))
    problems = []
    committed = {row["date"]: row for row in o["snow_days"]}
    if set(committed) != {d for d in snow if W0 <= date.fromisoformat(d) <= W1}:
        problems.append("snow day set differs from weather file")
    for day, row in committed.items():
        d = date.fromisoformat(day)
        rides = daily.get(day, 0)
        mean = baseline_mean[d.weekday()]
        if rides != row["rides"]:
            problems.append(f"{day} rides mine={rides} theirs={row['rides']}")
        if round(mean) != row["weekday_baseline_mean"]:
            problems.append(f"{day} baseline mine={round(mean)} theirs={row['weekday_baseline_mean']}")
        if abs(round(rides / mean, 3) - row["ratio"]) > 0.001:
            problems.append(f"{day} ratio mine={round(rides / mean, 3)} theirs={row['ratio']}")
    if problems:
        print("MISMATCH A50:", "; ".join(problems[:10]))
        raise SystemExit(1)
    print(f"PASS A50: {len(committed)} snow days, rides/baselines/ratios all match")


if __name__ == "__main__":
    main()
