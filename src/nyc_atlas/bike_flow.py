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
