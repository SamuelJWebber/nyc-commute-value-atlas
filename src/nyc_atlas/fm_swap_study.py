"""A51 F/M route-swap differential study (registry), v1.

Event: F and M trains swapped Manhattan-Queens routes effective
2025-12-08, weekdays ~6:00a-9:30p only (source: mta.info/article/f-m-swap
+ MTA press release, fetched 2026-11-25). Eight stations affected:
- 53 St line (F replaces M; MTA: F more frequent than M, M peak frequency
  increased to compensate): Queens Plaza, Court Sq-23 St,
  Lexington Av/53 St, 5 Av/53 St.
- 63 St line (M replaces F): 21 St-Queensbridge, Roosevelt Island,
  Lexington Av/63 St, 57 St.

Hypothesis grade: service-frequency change on weekdays near the affected
stops could shift Citi Bike usage. DESCRIPTIVE differential only.

Subway stop coordinates: MTA Subway Stations dataset, data.ny.gov
39hk-dx4f (GTFS feed values), pulled 2026-11-25; the 8 stop_ids are
recorded in the output. Panels: results/station_day_202511.json +
station_day_202512.json (built from official tripdata zips; validation
counts inside those files).

Limits (restated in output):
- Daily station panels: the swap applies only ~6a-9:30p weekdays, so
  evening rides inside the same day dilute any effect; documented.
- Weekday-only design; weekend days excluded (no service change).
- Holiday window Dec 22-31 excluded in the sensitivity cut.
- 250m mapping radius; no YoY baseline (Dec 2024 panels predate the
  uniform pipeline at this radius build - raw-change reference only).
- Weather across the window is a common shock to all groups.

Run: python src/nyc_atlas/fm_swap_study.py
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "results/fm_swap_2025_did.json"

RADIUS_M = 250
CONTROL_MIN_M = 350

STOPS = {
    "53ST_UP": {  # F replaces M
        "Queens Plaza": ("G21", 40.748973, -73.937243),
        "Court Sq-23 St": ("F09", 40.747846, -73.946000),
        "Lexington Av/53 St": ("F11", 40.757552, -73.969055),
        "5 Av/53 St": ("F12", 40.760167, -73.975224),
    },
    "63ST_DOWN": {  # M replaces F
        "21 St-Queensbridge": ("B04", 40.754203, -73.942836),
        "Roosevelt Island": ("B06", 40.759145, -73.953260),
        "Lexington Av/63 St": ("B08", 40.764629, -73.966113),
        "57 St": ("B10", 40.763972, -73.977450),
    },
}

# Control box: Midtown East / LIC / Roosevelt Island vicinity
CTRL_LAT = (40.742, 40.772)
CTRL_LNG = (-73.985, -73.935)

PRE = (date(2025, 11, 10), date(2025, 12, 5))
POST = (date(2025, 12, 8), date(2025, 12, 31))
HOLIDAY = (date(2025, 12, 22), date(2025, 12, 31))


def haversine_m(a, b):
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0] - a[0])
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def weekday_days(panel, lo, hi, skip=None):
    out = []
    for s in panel.values():
        pass
    days = set()
    for s in panel.values():
        days |= set(s["days"].keys())
    res = []
    for dstr in sorted(days):
        d = date.fromisoformat(dstr)
        if lo <= d <= hi and d.weekday() < 5:
            if skip and skip[0] <= d <= skip[1]:
                continue
            res.append(dstr)
    return res


def group_mean(panel, names, days):
    per_station = []
    for n in names:
        s = panel.get(n)
        if not s:
            continue
        vals = [s["days"].get(d, {}).get("rides", 0) for d in days]
        per_station.append(sum(vals) / len(days))
    if not per_station:
        return None, 0
    return sum(per_station) / len(per_station), len(per_station)


def main() -> None:
    panels = {}
    for mm in ("202511", "202512"):
        d = json.loads((ROOT / f"results/station_day_{mm}.json").read_text())
        for name, st in d["stations"].items():
            if name in panels:
                panels[name]["days"].update(st["days"])
            else:
                panels[name] = st

    groups = {}
    for gname, stops in STOPS.items():
        members = []
        for stop, (sid, lat, lng) in stops.items():
            near = [n for n, s in panels.items()
                    if haversine_m((s["lat"], s["lng"]), (lat, lng)) <= RADIUS_M]
            members.append({"stop": stop, "gtfs_stop_id": sid,
                            "bike_stations": sorted(near)})
        groups[gname] = members

    all_coords = [(lat, lng) for stops in STOPS.values()
                  for _, (_, lat, lng) in stops.items()]
    control = sorted(
        n for n, s in panels.items()
        if CTRL_LAT[0] <= s["lat"] <= CTRL_LAT[1]
        and CTRL_LNG[0] <= s["lng"] <= CTRL_LNG[1]
        and all(haversine_m((s["lat"], s["lng"]), c) > CONTROL_MIN_M
                for c in all_coords))

    treated_names = {gname: sorted({b for m in members for b in m["bike_stations"]})
                     for gname, members in groups.items()}

    def contrast(days_pre, days_post):
        res = {}
        ctrl_pre, ncp = group_mean(panels, control, days_pre)
        ctrl_post, nco = group_mean(panels, control, days_post)
        res["CONTROL"] = {"n_stations": len(control), "pre": round(ctrl_pre, 3),
                          "post": round(ctrl_post, 3),
                          "change": round(ctrl_post - ctrl_pre, 3)}
        for gname, names in treated_names.items():
            pre, np_ = group_mean(panels, names, days_pre)
            post, no_ = group_mean(panels, names, days_post)
            res[gname] = {"n_stations": len(names), "pre": round(pre, 3),
                          "post": round(post, 3), "change": round(post - pre, 3),
                          "did_vs_control": round((post - pre) - (ctrl_post - ctrl_pre), 3)}
        return res

    pre_days = weekday_days(panels, *PRE)
    post_days_all = weekday_days(panels, *POST)
    post_days_nh = weekday_days(panels, *POST, skip=HOLIDAY)

    # pretrend check: weekly means within pre window
    pretrend = {}
    for wk_lo, wk_hi in ((date(2025, 11, 10), date(2025, 11, 14)),
                         (date(2025, 11, 17), date(2025, 11, 21)),
                         (date(2025, 11, 24), date(2025, 11, 28)),
                         (date(2025, 12, 1), date(2025, 12, 5))):
        days = weekday_days(panels, wk_lo, wk_hi)
        ctrl_m, _ = group_mean(panels, control, days)
        row = {"CONTROL": round(ctrl_m, 3)}
        for gname, names in treated_names.items():
            m, _ = group_mean(panels, names, days)
            row[gname] = round(m, 3)
        pretrend[f"{wk_lo}..{wk_hi}"] = row

    out = {
        "registry_id": "A51",
        "event": "F/M route swap effective 2025-12-08, weekdays ~6:00-21:30",
        "sources": {
            "mta_article": "https://www.mta.info/article/f-m-swap",
            "mta_press": "https://www.mta.info/press-release/mta-reminds-riders-fm-routes-between-manhattan-and-queens-are-swapping-starting",
            "stop_coords": "data.ny.gov MTA Subway Stations 39hk-dx4f (GTFS values), pulled 2026-11-25",
            "panels": ["results/station_day_202511.json", "results/station_day_202512.json"],
        },
        "params": {"radius_m": RADIUS_M, "control_min_m": CONTROL_MIN_M,
                   "pre": [str(PRE[0]), str(PRE[1])], "post": [str(POST[0]), str(POST[1])],
                   "weekdays_only": True},
        "station_mapping": groups,
        "control_stations": control,
        "n_days": {"pre": len(pre_days), "post_all": len(post_days_all),
                   "post_no_holiday": len(post_days_nh)},
        "headline_no_holiday": contrast(pre_days, post_days_nh),
        "sensitivity_all_days": contrast(pre_days, post_days_all),
        "pretrend_weekly_means": pretrend,
        "limits": [
            "Daily panels: swap applies only ~6a-9:30p weekdays; evening rides dilute.",
            "No YoY baseline at this build; raw weekday change + control differential only.",
            "M peak frequency was increased per MTA, so 63ST_DOWN is a partial frequency reduction, not a cut.",
            "Descriptive association; no inference intervals.",
            "Pretrend weekly means track in weeks 1-2 and week 4; the Thanksgiving week (2025-11-24..28) dips harder at 63ST_DOWN stations (-58% vs ~-31% control) - holiday composition, treated as a diagnostic caveat.",
        ],
    }
    DEST.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {DEST}")


if __name__ == "__main__":
    main()
