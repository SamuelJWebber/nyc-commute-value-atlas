"""A50 descriptive: systemwide daily rides on IEM SN-flag days vs
weekday-matched non-snow days, 2026-02-01..2026-03-15.

Reproduces results/blizzard_2026_descriptive.json from the saved inputs:
  results/station_day_202602.json, results/station_day_202603.json
    (built by bike_station_day.py from the official Citi Bike trip files)
  results/weather_knyc_daily_2026.json
    (built by weather_daily.py / weather_hourly_v2.py from IEM KNYC
     reports; snow_flag = any wx code containing 'SN' that local day,
     presence proxy only)

Citywide exposure, no untreated group; NOT a causal estimate.
Run: python src/nyc_atlas/blizzard_descriptive.py
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / "results"
WINDOW = (date(2026, 2, 1), date(2026, 3, 15))
STORM_WINDOW = {"2026-02-22", "2026-02-23"}  # nyc.gov state of emergency:
# travel ban 9pm Feb 22 - noon Feb 23
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def systemwide_daily() -> dict[str, int]:
    daily: dict[str, int] = {}
    for month in ("202602", "202603"):
        panel = json.loads((RESULTS / f"station_day_{month}.json").read_text())
        for station in panel["stations"].values():
            for day, rides in station["days"].items():
                d = date.fromisoformat(day)
                if WINDOW[0] <= d <= WINDOW[1]:
                    daily[day] = daily.get(day, 0) + int(rides["rides"])
    return daily


def main() -> None:
    daily = systemwide_daily()
    weather = json.loads((RESULTS / "weather_knyc_daily_2026.json").read_text())
    snow = {d for d, v in weather["days"].items() if v.get("snow_flag")}

    baseline: dict[int, list[int]] = {i: [] for i in range(7)}
    d = WINDOW[0]
    while d <= WINDOW[1]:
        key = d.isoformat()
        if key not in snow and key in daily:
            baseline[d.weekday()].append(daily[key])
        d += timedelta(days=1)
    baseline_mean = {k: sum(v) / len(v) for k, v in baseline.items() if v}

    snow_days = []
    for key in sorted(snow):
        d = date.fromisoformat(key)
        if not (WINDOW[0] <= d <= WINDOW[1]):
            continue
        mean = baseline_mean[d.weekday()]
        rides = daily.get(key, 0)
        snow_days.append({
            "date": key,
            "weekday": WEEKDAYS[d.weekday()],
            "rides": rides,
            "weekday_baseline_mean": round(mean),
            "ratio": round(rides / mean, 3) if mean else None,
            "official_storm_window": key in STORM_WINDOW,
        })

    out = {
        "registry_id": "A50",
        "design": ("Descriptive: systemwide daily rides on IEM SN-flag days vs "
                   "weekday-matched non-snow days, Feb 1 - Mar 15 2026. Citywide "
                   "exposure, no untreated group; NOT a causal estimate. Storm "
                   "dating corroborated: nyc.gov state-of-emergency release "
                   "2026-02-22 (travel ban 9pm Feb 22 - noon Feb 23); NBC "
                   "storm-total coverage published 2026-02-24. wx codes are "
                   "presence proxy only."),
        "window": [WINDOW[0].isoformat(), WINDOW[1].isoformat()],
        "snow_days": snow_days,
    }
    path = RESULTS / "blizzard_2026_descriptive.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {path} ({len(snow_days)} SN-flag days)")


if __name__ == "__main__":
    main()
