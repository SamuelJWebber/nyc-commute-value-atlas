"""Station flow imbalance from monthly trip data: departures minus arrivals.

Net trip flow measures where bikes would drain or accumulate WITHOUT
rebalancing - i.e. rebalancing pressure. It is NOT station availability:
Citi Bike actively moves bikes, so an empty-dock rate needs GBFS station
status data (the availability collector is deliberately off). Use this to
rank stations by structural flow asymmetry toward the usage/availability
question, not as a claim about observed empty/full stations.
"""

from __future__ import annotations

import csv
import io
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

AM_PEAK = range(7, 10)   # 07:00-09:59 local
PM_PEAK = range(16, 20)  # 16:00-19:59 local


def flow_trip_rows(rows: Iterable[Mapping[str, str]],
                   seen_ride_ids: set | None = None) -> dict[str, Any]:
    """Stream per-station departures/arrivals from trip CSV rows.

    started_at is published naive local New York time (same basis as
    bike_trips.aggregate_trip_rows). Rows missing start or end station are
    skipped. Duplicates (by ride_id) counted, not re-counted, when
    seen_ride_ids is provided.
    """
    stations: dict[str, dict[str, Any]] = {}
    total = 0
    skipped = 0
    duplicates = 0

    def bump(sid: str, name: str, lat: str, lng: str, depart: bool,
             peak: str | None) -> None:
        st = stations.setdefault(sid, {"name": name, "lat": float("nan"),
                                       "lng": float("nan"), "departures": 0,
                                       "arrivals": 0, "am_net": 0,
                                       "pm_net": 0})
        if st["name"] != name and name:
            st["name"] = st["name"] or name
        try:
            if st["lat"] != st["lat"]:  # nan
                st["lat"] = float(lat)
                st["lng"] = float(lng)
        except (ValueError, TypeError):
            pass
        if depart:
            st["departures"] += 1
            if peak == "am":
                st["am_net"] += 1
            elif peak == "pm":
                st["pm_net"] += 1
        else:
            st["arrivals"] += 1
            if peak == "am":
                st["am_net"] -= 1
            elif peak == "pm":
                st["pm_net"] -= 1

    for row in rows:
        ssid = (row.get("start_station_id") or "").strip()
        esid = (row.get("end_station_id") or "").strip()
        started = (row.get("started_at") or "").strip()
        if not ssid or not esid or not started:
            skipped += 1
            continue
        ride_id = (row.get("ride_id") or "").strip()
        if seen_ride_ids is not None and ride_id:
            if ride_id in seen_ride_ids:
                duplicates += 1
                continue
            seen_ride_ids.add(ride_id)
        total += 1
        try:
            hour = int(started[11:13])
        except (ValueError, IndexError):
            hour = -1
        peak = "am" if hour in AM_PEAK else "pm" if hour in PM_PEAK else None
        bump(ssid, (row.get("start_station_name") or "").strip(),
             row.get("start_lat") or "", row.get("start_lng") or "", True, peak)
        bump(esid, (row.get("end_station_name") or "").strip(),
             row.get("end_lat") or "", row.get("end_lng") or "", False, peak)

    for st in stations.values():
        st["net"] = st["departures"] - st["arrivals"]
    return {"total_rides": total, "rows_skipped": skipped,
            "duplicate_rides_skipped": duplicates, "stations": stations}


def merge_flow_parts(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine per-part flow dicts (identity fields from first sighting)."""
    combined: dict[str, Any] = {"total_rides": 0, "rows_skipped": 0,
                                "duplicate_rides_skipped": 0, "stations": {}}
    for part in parts:
        combined["total_rides"] += part["total_rides"]
        combined["rows_skipped"] += part["rows_skipped"]
        combined["duplicate_rides_skipped"] += part["duplicate_rides_skipped"]
        for sid, st in part["stations"].items():
            prev = combined["stations"].get(sid)
            if prev is None:
                combined["stations"][sid] = dict(st)
                continue
            for key in ("departures", "arrivals", "net", "am_net", "pm_net"):
                prev[key] = prev.get(key, 0) + st.get(key, 0)
    return combined


def run_month_flow(zip_path: Path) -> dict[str, Any]:
    """MANUAL ONLY: flow imbalance for every CSV part of a monthly zip."""
    parts = []
    part_sizes: dict[str, int] = {}
    seen: set = set()
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.endswith(".csv"):
                continue
            with zf.open(name) as fh:
                text = io.TextIOWrapper(fh, encoding="utf-8", errors="replace")
                part = flow_trip_rows(csv.DictReader(text), seen)
            parts.append(part)
            part_sizes[name] = part["total_rides"]
    combined = merge_flow_parts(parts)
    combined["file_parts"] = part_sizes
    return combined


def top_imbalance(stations: Mapping[str, Mapping[str, Any]], n: int = 20,
                  key: str = "net") -> dict[str, list]:
    """Top n stations by |net| in each direction (positive = net outflow)."""
    items = sorted(stations.items(), key=lambda kv: kv[1].get(key, 0))
    def view(pairs):
        return [{"station_id": sid, "name": st["name"], key: st[key],
                 "departures": st["departures"], "arrivals": st["arrivals"]}
                for sid, st in pairs]
    return {"net_inflow": view(items[:n]), "net_outflow": view(items[-n:][::-1])}


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    import math
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def attach_capacity(stations: dict[str, dict[str, Any]],
                    info: Mapping[str, Mapping[str, Any]],
                    max_dist_m: float = 60.0) -> dict[str, Any]:
    """Match trip stations to GBFS station_info by nearest coordinate.

    Tripdata uses legacy short station IDs that no longer match GBFS IDs,
    so matching is by nearest coordinate within max_dist_m. Adds capacity,
    rides_per_dock_day (31-day October basis), and net_pct_of_capacity.
    Returns {"matched": n, "unmatched": n, "unmatched_ids": [...]}.
    """
    import math
    points = [(i["lat"], i["lon"], i.get("capacity"))
              for i in info.values()
              if i.get("lat") is not None and i.get("lon") is not None]
    matched = 0
    unmatched_ids: list[str] = []
    for sid, st in stations.items():
        lat, lng = st.get("lat"), st.get("lng")
        if lat is None or lng is None or math.isnan(lat) or math.isnan(lng):
            unmatched_ids.append(sid)
            continue
        best = min(points, key=lambda p: _haversine_m(lat, lng, p[0], p[1]))
        if _haversine_m(lat, lng, best[0], best[1]) > max_dist_m or not best[2]:
            unmatched_ids.append(sid)
            continue
        cap = best[2]
        st["capacity"] = cap
        st["rides_per_dock_day"] = round(
            (st["departures"] + st["arrivals"]) / 31.0 / cap, 3)
        st["net_pct_of_capacity"] = round(100.0 * st["net"] / cap, 1)
        matched += 1
    return {"matched": matched, "unmatched": len(unmatched_ids),
            "unmatched_ids": sorted(unmatched_ids)[:50],
            "match_rule": f"nearest GBFS station coordinate within {max_dist_m}m"}
