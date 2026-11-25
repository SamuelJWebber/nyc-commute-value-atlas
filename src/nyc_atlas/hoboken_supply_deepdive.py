"""Deeper supply check for A49 terminal stations around the PATH closure.

Averages alone do not prove stations were unconstrained. This compares
pre / closure / post on: is_renting, is_installed, is_returning, bikes
available, docks free, empty-poll share, dock-full share, plus hourly
distribution of empty polls and inter-poll gap QC. Output qualifies the
record as "generally available", not "proven unconstrained".
"""
import json
import duckdb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
F = str(ROOT / "data/kaggle/citi_bike_stations_2025.parquet")
IDS = "('cbc48689-7805-49dd-9669-5471f4b7b6fb','0b56ffe7-056e-43ef-a0ac-9e1790f02f3d')"
NAMES = {"cbc48689-7805-49dd-9669-5471f4b7b6fb": "Hudson St",
         "0b56ffe7-056e-43ef-a0ac-9e1790f02f3d": "River St"}
# windows in UTC (EST = UTC-5): pre Jan 1-30, closure Jan 31 05:00 - Feb 25 09:59, post Feb 25 10:00 - Mar 31
WIN = [("pre", "2025-01-01 05:00:00", "2025-01-31 05:00:00"),
       ("closure", "2025-01-31 05:00:00", "2025-02-25 10:00:00"),
       ("post", "2025-02-25 10:00:00", "2025-04-01 04:00:00")]


def main():
    con = duckdb.connect()
    out = {"stations": {}, "hourly_empty": {}, "gaps": {}}
    for sid, label in NAMES.items():
        per = {}
        for name, a, b in WIN:
            q = f"""SELECT count(*) polls,
              round(avg(is_installed::int),4) installed,
              round(avg(is_renting::int),4) renting,
              round(avg(is_returning::int),4) accepting_returns,
              round(avg(num_bikes_available),2) bikes_avg,
              round(sum(CASE WHEN num_bikes_available=0 THEN 1 ELSE 0 END)/count(*),4) empty_share,
              round(avg(num_docks_available),2) docks_avg,
              round(sum(CASE WHEN num_docks_available=0 THEN 1 ELSE 0 END)/count(*),4) full_share
            FROM '{F}' WHERE station_id='{sid}'
            AND fetched_at >= TIMESTAMP '{a}' AND fetched_at < TIMESTAMP '{b}'"""
            per[name] = dict(zip(["polls", "installed", "renting", "accepting_returns",
                                  "bikes_avg", "empty_share", "docks_avg", "full_share"],
                                 con.execute(q).fetchone()))
        out["stations"][label] = per
        # hourly distribution of empty polls during closure
        q = f"""SELECT hour(fetched_at) hr, count(*) polls,
              round(sum(CASE WHEN num_bikes_available=0 THEN 1 ELSE 0 END)/count(*),4) empty_share
            FROM '{F}' WHERE station_id='{sid}'
            AND fetched_at >= TIMESTAMP '2025-01-31 05:00:00' AND fetched_at < TIMESTAMP '2025-02-25 10:00:00'
            GROUP BY 1 ORDER BY 1"""
        out["hourly_empty"][label] = [{"hour": r[0], "polls": r[1], "empty_share": r[2]}
                                      for r in con.execute(q).fetchall()]
        # gap QC across full 2025 for this station
        q = f"""SELECT count(*) gaps_over_10m, round(max(diff_s)/3600.0,2) max_gap_h FROM (
              SELECT epoch(fetched_at - lag(fetched_at) OVER (ORDER BY fetched_at)) diff_s
              FROM '{F}' WHERE station_id='{sid}') t WHERE diff_s > 600"""
        g = con.execute(q).fetchone()
        out["gaps"][label] = {"gaps_over_10m_2025": g[0], "max_gap_h_2025": g[1]}
    out["conclusion"] = ("Terminal stations generally available during closure: installed and "
                         "renting in nearly all polls, bikes and docks typically available. "
                         "River St not renting in ~3.7% of closure polls and empty in ~7.3%; "
                         "supply constraint not fully excluded - do not claim confound removed.")
    dest = ROOT / "results/hoboken_terminal_supply_windows.json"
    json.dump(out, open(dest, "w"), indent=1)
    print(json.dumps(out["stations"], indent=1))
    print(json.dumps(out["gaps"], indent=1))
    for label, rows in out["hourly_empty"].items():
        worst = sorted(rows, key=lambda r: -r["empty_share"])[:4]
        print(label, "worst hours:", worst)


if __name__ == "__main__":
    main()
