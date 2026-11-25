"""Station-day aggregation of monthly tripdata for event-study analysis.

One streaming pass over a monthly zip, keyed by (start_station_name, date):
departures, e-bike departures, duration minutes, and start-to-end
straight-line distance (a DISTANCE PROXY only - tripdata has no GPS traces,
so actual riding mileage is not observable). Also records each station's
modal coordinates and first/last active dates, so station openings and
closures inside the window are visible instead of silently unbalanced.

MANUAL ONLY like the other aggregators; tests run offline on CSV fixtures.
"""

from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def aggregate_station_days(zip_path: Path) -> dict[str, Any]:
    """Stream every CSV part; returns station-day panel for one month."""
    # station -> date -> [rides, ebike_rides, duration_min, distance_km]
    days: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(lambda: [0, 0, 0.0, 0.0]))
    coords: dict[str, Counter] = defaultdict(Counter)
    seen: set = set()
    total = skipped = duplicates = 0
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.endswith(".csv") or name.startswith("__MACOSX"):
                continue
            with zf.open(name) as fh:
                for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace")):
                    rid = row.get("ride_id") or ""
                    if rid and rid in seen:
                        duplicates += 1
                        continue
                    if rid:
                        seen.add(rid)
                    station = (row.get("start_station_name") or "").strip()
                    started = row.get("started_at") or ""
                    if not station or len(started) < 10:
                        skipped += 1
                        continue
                    total += 1
                    date = started[:10]
                    cell = days[station][date]
                    cell[0] += 1
                    if row.get("rideable_type") == "electric_bike":
                        cell[1] += 1
                    try:
                        t0 = started
                        t1 = row.get("ended_at") or ""
                        from datetime import datetime
                        dur = (datetime.fromisoformat(t1) - datetime.fromisoformat(t0)).total_seconds() / 60.0
                        if 0 < dur < 24 * 60:
                            cell[2] += dur
                    except (ValueError, TypeError):
                        pass
                    try:
                        d = haversine_km(float(row["start_lat"]), float(row["start_lng"]),
                                         float(row["end_lat"]), float(row["end_lng"]))
                        if 0 < d < 100:
                            cell[3] += d
                    except (ValueError, TypeError, KeyError):
                        pass
                    try:
                        coords[station][(round(float(row["start_lat"]), 5),
                                         round(float(row["start_lng"]), 5))] += 1
                    except (ValueError, TypeError, KeyError):
                        pass
    stations = {}
    for station, by_date in days.items():
        active = sorted(by_date)
        stations[station] = {
            "days": {d: {"rides": int(v[0]), "ebike": int(v[1]),
                         "duration_min": round(v[2], 1),
                         "distance_km_proxy": round(v[3], 2)}
                     for d, v in sorted(by_date.items())},
            "first_active": active[0],
            "last_active": active[-1],
            "lat": coords[station].most_common(1)[0][0][0] if coords[station] else None,
            "lng": coords[station].most_common(1)[0][0][1] if coords[station] else None,
        }
    return {
        "total_rides": total,
        "rows_skipped": skipped,
        "duplicate_rides_skipped": duplicates,
        "n_stations": len(stations),
        "stations": stations,
    }


def to_rows(agg: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten the nested panel to one dict per station-day for pandas."""
    rows = []
    for station, s in agg["stations"].items():
        for date, v in s["days"].items():
            rows.append({"station": station, "date": date, **v,
                         "lat": s["lat"], "lng": s["lng"],
                         "first_active": s["first_active"],
                         "last_active": s["last_active"]})
    return rows


if __name__ == "__main__":
    import sys
    agg = aggregate_station_days(Path(sys.argv[1]))
    out = Path(sys.argv[2])
    json.dump(agg, open(out, "w"))
    print(f"stations={agg['n_stations']} rides={agg['total_rides']} "
          f"skipped={agg['rows_skipped']} dupes={agg['duplicate_rides_skipped']} -> {out}")
