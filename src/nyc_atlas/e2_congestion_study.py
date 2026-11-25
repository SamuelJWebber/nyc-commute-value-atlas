"""E2 congestion-pricing launch differential study (registry), v1.

Event: NYC congestion pricing (Central Business District tolling) started
2025-01-05 (source: governor.ny.gov / MTA; verified earlier this session).
Treatment proxy: Citi Bike stations inside the CBD (Manhattan south of
60th St). The toll is a cost on driving into the zone; a substitution
signal would show as relatively higher bike usage at CBD stations.

DESCRIPTIVE differential only. Hard limits (restated in output):
- A15 (Citi Bike member e-bike price increase, 2025-01-06) lands the same
  week. It is system-wide, so it shifts treated and control together in
  levels, but it can INTERACT with the toll response; entanglement is
  documented, not resolved.
- No YoY baseline: Jan 2024 panels are not built (2023-12/2024-01
  tripdata not pulled). Raw pre/post + control differential only.
- No inference intervals; weather is a common shock.

Panels: station_day_202411/202412 (built 2026-11-25 from fresh official
zips, sha256 recorded in the output) + station_day_202501/202502.

Run: python src/nyc_atlas/e2_congestion_study.py
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "results/e2_congestion_2025_did.json"

INPUT_SHA256 = {
    "202411-citibike-tripdata.zip": "92912a6907ea5029907dd6c95d80cbf7cd3560f2da5014ab23dbee1851189a88",
    "202412-citibike-tripdata.zip": "c83f6e01ef4a288a3940ae08373593bd282cbe7dee6e79a854ba993486b0cdeb",
}

CBD = {"lat": (40.700, 40.764), "lng": (-74.020, -73.940)}   # Manhattan <= 60th St
MAN_NORTH = {"lat": (40.764, 40.830), "lng": (-74.020, -73.920)}  # Manhattan 60th-96th

PRE = (date(2024, 11, 4), date(2025, 1, 3))
POST = (date(2025, 1, 6), date(2025, 2, 14))
HOLIDAYS = [(date(2024, 11, 28), date(2024, 11, 29)),
            (date(2024, 12, 22), date(2025, 1, 1))]


def in_box(lat, lng, box):
    return box["lat"][0] <= lat <= box["lat"][1] and box["lng"][0] <= lng <= box["lng"][1]


def main() -> None:
    panels = {}
    for mm in ("202411", "202412", "202501", "202502"):
        d = json.loads((ROOT / f"results/station_day_{mm}.json").read_text())
        for name, st in d["stations"].items():
            if name in panels:
                panels[name]["days"].update(st["days"])
            else:
                panels[name] = st

    treated = sorted(n for n, s in panels.items() if in_box(s["lat"], s["lng"], CBD))
    ctrl_all = sorted(n for n, s in panels.items() if not in_box(s["lat"], s["lng"], CBD))
    ctrl_north = sorted(n for n, s in panels.items() if in_box(s["lat"], s["lng"], MAN_NORTH))

    def window_days(lo, hi, skip_holidays, weekdays_only):
        days = sorted({day for s in panels.values() for day in s["days"]})
        out = []
        for dstr in days:
            d = date.fromisoformat(dstr)
            if not (lo <= d <= hi):
                continue
            if weekdays_only and d.weekday() >= 5:
                continue
            if skip_holidays and any(a <= d <= b for a, b in HOLIDAYS):
                continue
            out.append(dstr)
        return out

    def group_mean(names, days):
        vals = []
        for n in names:
            s = panels[n]
            vals.append(sum(s["days"].get(d, {}).get("rides", 0) for d in days) / len(days))
        return sum(vals) / len(vals)

    def contrast(pre_days, post_days):
        res = {}
        all_days = pre_days + post_days
        for label, names in (("TREATED_CBD", treated),
                             ("CONTROL_ALL_OUTSIDE", ctrl_all),
                             ("CONTROL_MANHATTAN_NORTH", ctrl_north)):
            active = [n for n in names
                      if sum(panels[n]["days"].get(d, {}).get("rides", 0)
                             for d in all_days) > 0]
            pre, post = group_mean(active, pre_days), group_mean(active, post_days)
            res[label] = {"n_stations": len(active), "pre": round(pre, 3),
                          "post": round(post, 3), "change": round(post - pre, 3),
                          "pct_change": round(100.0 * (post - pre) / pre, 2)}
        t = res["TREATED_CBD"]["change"]
        res["did_vs_all_outside"] = round(t - res["CONTROL_ALL_OUTSIDE"]["change"], 3)
        res["did_vs_manhattan_north"] = round(t - res["CONTROL_MANHATTAN_NORTH"]["change"], 3)
        tp = res["TREATED_CBD"]["pct_change"]
        res["pct_did_vs_all_outside"] = round(tp - res["CONTROL_ALL_OUTSIDE"]["pct_change"], 2)
        res["pct_did_vs_manhattan_north"] = round(tp - res["CONTROL_MANHATTAN_NORTH"]["pct_change"], 2)
        return res

    pre_days = window_days(*PRE, True, False)
    post_days = window_days(*POST, False, False)
    pre_wd = window_days(*PRE, True, True)
    post_wd = window_days(*POST, False, True)

    pretrend = {}
    for wk in ((date(2024, 11, 4), date(2024, 11, 8)),
               (date(2024, 11, 11), date(2024, 11, 15)),
               (date(2024, 11, 18), date(2024, 11, 22)),
               (date(2024, 11, 25), date(2024, 11, 29)),
               (date(2024, 12, 2), date(2024, 12, 6)),
               (date(2024, 12, 9), date(2024, 12, 13)),
               (date(2024, 12, 16), date(2024, 12, 20))):
        days = window_days(*wk, False, True)
        if not days:
            continue
        tm, cm, nm = (group_mean(treated, days), group_mean(ctrl_all, days),
                      group_mean(ctrl_north, days))
        pretrend[f"{wk[0]}..{wk[1]}"] = {
            "TREATED_CBD": round(tm, 3),
            "CONTROL_ALL_OUTSIDE": round(cm, 3),
            "CONTROL_MANHATTAN_NORTH": round(nm, 3),
            "ratio_cbd_vs_all_outside": round(tm / cm, 3),
            "ratio_cbd_vs_manhattan_north": round(tm / nm, 3),
        }

    out = {
        "registry_id": "E2",
        "event": "Congestion pricing (CBD tolling) started 2025-01-05",
        "source": "governor.ny.gov 2024 announcement + MTA; verified 2026-11-25",
        "input_sha256": INPUT_SHA256,
        "panels": [f"results/station_day_{mm}.json" for mm in ("202411", "202412", "202501", "202502")],
        "params": {"cbd_box": CBD, "manhattan_north_box": MAN_NORTH,
                   "pre": [str(PRE[0]), str(PRE[1])], "post": [str(POST[0]), str(POST[1])],
                   "holidays_excluded": [[str(a), str(b)] for a, b in HOLIDAYS]},
        "n_days": {"pre": len(pre_days), "post": len(post_days),
                   "pre_weekdays": len(pre_wd), "post_weekdays": len(post_wd)},
        "headline_all_days": contrast(pre_days, post_days),
        "sensitivity_weekdays": contrast(pre_wd, post_wd),
        "pretrend_weekly_means": pretrend,
        "limits": [
            "A15 price increase (2025-01-06) lands the same week: system-wide common shock in levels, possible interaction with the toll response - entanglement documented, not resolved.",
            "No YoY baseline (Jan 2024 panels not built); raw pre/post + control differential only.",
            "Descriptive association; no inference intervals; weather is a common shock.",
            "Treatment is station location inside the CBD, a proxy for zone-related demand, not individual tolled trips.",
            "Levels fall steeply into winter, so level DiD overstates a treated decline; read the pct_change differential as the primary contrast.",
            "Groups per contrast are restricted to stations with any ride in that contrast's windows.",
        ],
    }
    DEST.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {DEST}")


if __name__ == "__main__":
    main()
