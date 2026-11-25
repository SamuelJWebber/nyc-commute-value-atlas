"""E5 subway/bus base-fare increase differential study (registry), v1.

Event: NYCT base fare $2.90 -> $3.00 effective 2026-01-04 (source: MTA
official - mta.info/fares-tolls/2025-changes and the NYCTA Passenger
Tariff effective January 4, 2026, both verified 2026-11-25).
Mechanism: substitute price rises; short subway trips could shift to
bike share. Treated proxy: Citi Bike stations within 250m of a subway
stop; control: stations >500m from every subway stop (NYC panels only).

DESCRIPTIVE differential only. Hard limits (restated in output):
- Citi Bike's own Jan 2026 price increases (A16 2026-01-05, A17
  2026-01-28) are system-wide common shocks in the same month -
  entanglement documented, not resolved.
- YoY reference window (Jan 2025) contains the congestion-pricing launch
  (E2): a treated baseline, not a clean control year.
- +3.4% fare change is small; monthly/daily station noise likely swamps
  it - weak standalone, per the registry.

Subway stop coordinates: data/subway_stations.json = data.ny.gov MTA
Subway Stations 39hk-dx4f (GTFS values), pulled 2026-11-25.
Panels: station_day_{202411,202412,202501,202502,202511,202512,202601,
202602}.json (official tripdata zips; validation counts inside).

Run: python src/nyc_atlas/e5_fare_study.py
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "results/e5_fare_2026_did.json"

NEAR_M = 250
FAR_M = 500
PRE = (date(2025, 11, 10), date(2025, 12, 31))
POST = (date(2026, 1, 5), date(2026, 2, 13))
YOY_SHIFT = 365  # days
HOLIDAYS = [(date(2025, 11, 27), date(2025, 11, 28)),
            (date(2025, 12, 22), date(2026, 1, 1)),
            (date(2024, 11, 28), date(2024, 11, 29)),
            (date(2024, 12, 22), date(2025, 1, 1))]


def haversine_m(a, b):
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0] - a[0])
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def main() -> None:
    panels = {}
    for mm in ("202411", "202412", "202501", "202502",
               "202511", "202512", "202601", "202602"):
        d = json.loads((ROOT / f"results/station_day_{mm}.json").read_text())
        for name, st in d["stations"].items():
            if name in panels:
                panels[name]["days"].update(st["days"])
            else:
                panels[name] = st

    subs = json.loads((ROOT / "data/subway_stations.json").read_text())
    sub_coords = [(float(r["gtfs_latitude"]), float(r["gtfs_longitude"])) for r in subs]

    near, far = [], []
    for n, s in panels.items():
        c = (s["lat"], s["lng"])
        dmin = min(haversine_m(c, sc) for sc in sub_coords)
        if dmin <= NEAR_M:
            near.append(n)
        elif dmin > FAR_M:
            far.append(n)

    def window_days(lo, hi):
        days = sorted({day for s in panels.values() for day in s["days"]})
        return [d for d in days
                if lo <= date.fromisoformat(d) <= hi
                and not any(a <= date.fromisoformat(d) <= b for a, b in HOLIDAYS)]

    def group_mean(names, days):
        vals = [sum(panels[n]["days"].get(d, {}).get("rides", 0) for d in days) / len(days)
                for n in names]
        return sum(vals) / len(vals)

    def contrast(pre_days, post_days):
        res = {}
        all_days = pre_days + post_days
        for label, names in (("NEAR_SUBWAY_250M", near), ("FAR_500M", far)):
            active = [n for n in names
                      if sum(panels[n]["days"].get(d, {}).get("rides", 0)
                             for d in all_days) > 0]
            pre, post = group_mean(active, pre_days), group_mean(active, post_days)
            res[label] = {"n_stations": len(active), "pre": round(pre, 3),
                          "post": round(post, 3), "change": round(post - pre, 3),
                          "pct_change": round(100.0 * (post - pre) / pre, 2)}
        res["pct_did_near_minus_far"] = round(
            res["NEAR_SUBWAY_250M"]["pct_change"] - res["FAR_500M"]["pct_change"], 2)
        return res

    pre_days = window_days(*PRE)
    post_days = window_days(*POST)
    yoy_pre = window_days(*(d.fromordinal(d.toordinal() - YOY_SHIFT) for d in PRE))
    yoy_post = window_days(*(d.fromordinal(d.toordinal() - YOY_SHIFT) for d in POST))

    headline = contrast(pre_days, post_days)
    reference = contrast(yoy_pre, yoy_post)

    pretrend = {}
    for wk in ((date(2025, 11, 10), date(2025, 11, 14)),
               (date(2025, 11, 17), date(2025, 11, 21)),
               (date(2025, 11, 24), date(2025, 11, 28)),
               (date(2025, 12, 1), date(2025, 12, 5)),
               (date(2025, 12, 8), date(2025, 12, 12)),
               (date(2025, 12, 15), date(2025, 12, 19))):
        days = window_days(*wk)
        if days:
            nm_, fm_ = group_mean(near, days), group_mean(far, days)
            pretrend[f"{wk[0]}..{wk[1]}"] = {
                "NEAR_SUBWAY_250M": round(nm_, 3), "FAR_500M": round(fm_, 3),
                "ratio_near_over_far": round(nm_ / fm_, 3)}

    out = {
        "registry_id": "E5",
        "event": "NYCT base fare $2.90 -> $3.00 effective 2026-01-04",
        "sources": {
            "mta_fares_page": "https://www.mta.info/fares-tolls/2025-changes",
            "tariff": "https://www.mta.info/document/195636",
            "stop_coords": "data/subway_stations.json (data.ny.gov 39hk-dx4f, GTFS values, pulled 2026-11-25)",
        },
        "params": {"near_m": NEAR_M, "far_m": FAR_M,
                   "pre": [str(PRE[0]), str(PRE[1])], "post": [str(POST[0]), str(POST[1])],
                   "holidays_excluded": [[str(a), str(b)] for a, b in HOLIDAYS]},
        "n_days": {"pre": len(pre_days), "post": len(post_days),
                   "yoy_pre": len(yoy_pre), "yoy_post": len(yoy_post)},
        "headline_2026": headline,
        "yoy_treated_baseline_2025": reference,
        "diff_vs_treated_baseline": round(
            headline["pct_did_near_minus_far"] - reference["pct_did_near_minus_far"], 2),
        "pretrend_weekly_means": pretrend,
        "limits": [
            "A16/A17 (Citi Bike's own Jan 2026 price increases) are system-wide common shocks in the same month - entanglement documented, not resolved.",
            "YoY reference contains the congestion-pricing launch (E2): treated baseline, not a clean control year.",
            "+3.4% fare change is small; daily station noise likely swamps it - weak standalone per the registry.",
            "Descriptive association; no inference intervals; weather is a common shock.",
            "Groups per contrast are restricted to stations with any ride in that contrast's windows (stations closed before a window would otherwise average in zeros).",
        ],
    }
    DEST.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {DEST}")


if __name__ == "__main__":
    main()
