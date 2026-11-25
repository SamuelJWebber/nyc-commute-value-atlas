"""Aggregate Citi Bike monthly trip-data CSVs into usage metrics.

Source: published monthly trip files (citibikenyc.com/system-data,
s3.amazonaws.com/tripdata). One file is one month of real rides with start
station, rider type (member/casual), bike type and timestamps - the
historical usage evidence GBFS snapshots can never provide.

Aggregation is a single streaming pass keyed by start station (a few
thousand keys), so memory stays flat over ~5M-row months. Neighborhood
rollup happens afterwards by joining station coordinates and the existing
NTA catchment polygons, exactly the same catchments as the availability
analysis. Network access is MANUAL ONLY; tests run offline on CSV fixtures.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .bike_value import default_code_to_neighborhood, fetch_json
from .fetch import PUBLIC_ENDPOINTS
from .geo import assign_point, load_nta_polygons


def aggregate_trip_rows(
    rows: Iterable[Mapping[str, str]], seen_ride_ids: set | None = None
) -> dict[str, Any]:
    """Stream-aggregate trip CSV rows (DictReader output).

    started_at/ended_at are published as naive local New York times (the
    system-data page documents local time; the observed 8am/5pm peaks
    corroborate). seen_ride_ids, when provided, deduplicates across rows and
    across monthly file parts; duplicate rows are counted, not re-counted.
    """
    by_station: dict[str, Counter] = {}
    hourly = Counter()
    weekday = Counter()
    rider_type = Counter()
    bike_type = Counter()
    rider_by_bike = Counter()
    total = 0
    skipped = 0
    duplicates = 0
    for row in rows:
        sid = (row.get("start_station_id") or "").strip()
        started = (row.get("started_at") or "").strip()
        if not sid or not started:
            skipped += 1
            continue
        ride_id = (row.get("ride_id") or "").strip()
        if seen_ride_ids is not None and ride_id:
            if ride_id in seen_ride_ids:
                duplicates += 1
                continue
            seen_ride_ids.add(ride_id)
        total += 1
        c = by_station.setdefault(sid, Counter())
        if "name" not in c:
            c["name"] = (row.get("start_station_name") or "").strip()
            try:
                c["lat"] = float(row.get("start_lat") or "nan")
                c["lng"] = float(row.get("start_lng") or "nan")
            except ValueError:
                c["lat"] = c["lng"] = float("nan")
        c["rides"] += 1
        rt = (row.get("member_casual") or "unknown").strip()
        bt = (row.get("rideable_type") or "unknown").strip()
        c[rt] += 1
        rider_type[rt] += 1
        bike_type[bt] += 1
        rider_by_bike[f"{rt}|{bt}"] += 1
        try:
            ts = datetime.fromisoformat(started)
            hourly[ts.hour] += 1
            weekday[ts.strftime("%A")] += 1
        except ValueError:
            skipped += 1
    return {
        "total_rides": total,
        "rows_skipped": skipped,
        "duplicate_rides_skipped": duplicates,
        "timestamp_basis": "started_at is published local New York time (naive)",
        "by_rider_type": dict(rider_type),
        "by_bike_type": dict(bike_type),
        "by_rider_and_bike": dict(rider_by_bike),
        "by_start_hour": {str(h): hourly[h] for h in sorted(hourly)},
        "by_weekday": dict(weekday),
        "by_start_station": {sid: dict(c) for sid, c in by_station.items()},
    }


def rollup_by_neighborhood(
    by_station: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Join per-station ride counts to NTA catchments via the trip file's own
    start-station coordinates (tripdata uses legacy short station IDs that no
    longer match current GBFS IDs, so GBFS is not a usable join key)."""
    import math

    polys = load_nta_polygons()
    code_map = default_code_to_neighborhood()
    out: dict[str, Counter] = {}
    unmatched = 0
    for sid, counts in by_station.items():
        lat, lng = counts.get("lat"), counts.get("lng")
        if lat is None or lng is None or math.isnan(lat) or math.isnan(lng):
            unmatched += counts.get("rides", 0)
            continue
        code = assign_point(float(lng), float(lat), polys)
        name = code_map.get(code) if code else None
        if name is None:
            unmatched += counts.get("rides", 0)
            continue
        c = out.setdefault(name, Counter())
        for k, v in counts.items():
            if k in ("name", "lat", "lng"):
                continue
            c[k] += int(v)
    result = {name: dict(c) for name, c in sorted(out.items())}
    result["_unmatched_rides"] = unmatched  # rides starting outside the curated catchments
    return result


def fetch_station_info() -> dict[str, dict[str, Any]]:
    """MANUAL ONLY: station_id -> {lat, lon, capacity} from live GBFS."""
    info = fetch_json(PUBLIC_ENDPOINTS["citibike_station_info"].base_url)
    return {
        s["station_id"]: {"lat": s["lat"], "lon": s["lon"], "capacity": s.get("capacity")}
        for s in info["data"]["stations"]
    }


def aggregate_month_zip(zip_path: Path) -> dict[str, Any]:
    """MANUAL ONLY: stream every CSV part of a monthly tripdata zip."""
    combined: dict[str, Any] = {}
    seen: set = set()
    part_sizes: dict[str, int] = {}
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.endswith(".csv"):
                continue
            with zf.open(name) as fh:
                text = io.TextIOWrapper(fh, encoding="utf-8", errors="replace")
                part = aggregate_trip_rows(csv.DictReader(text), seen)
            part_sizes[name] = part["total_rides"]
            if not combined:
                combined = part
                continue
            combined["total_rides"] += part["total_rides"]
            combined["rows_skipped"] += part["rows_skipped"]
            combined["duplicate_rides_skipped"] += part["duplicate_rides_skipped"]
            for key in ("by_rider_type", "by_bike_type", "by_start_hour", "by_weekday", "by_rider_and_bike"):
                merged = Counter(combined[key])
                merged.update(part[key])
                combined[key] = dict(merged)
            for sid, counts in part["by_start_station"].items():
                prev = combined["by_start_station"].get(sid)
                if prev is None:
                    combined["by_start_station"][sid] = counts
                    continue
                # preserve identity fields from first sighting; sum ride counts
                for key, val in counts.items():
                    if key in ("name", "lat", "lng"):
                        continue
                    prev[key] = prev.get(key, 0) + val
                combined["by_start_station"][sid] = prev
    combined["file_parts"] = part_sizes  # completeness audit: per-part ride counts
    return combined


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", required=True, help="Path to a downloaded monthly tripdata zip.")
    parser.add_argument("--output", required=True, help="Where to write the aggregate JSON.")
    args = parser.parse_args(argv)
    agg = aggregate_month_zip(Path(args.zip))
    agg["neighborhood_rollup"] = rollup_by_neighborhood(agg.pop("by_start_station"))
    agg["catchment"] = "curated NTA-2020 polygons (geo.NEIGHBORHOOD_NTA_MAP), same as availability analysis"
    Path(args.output).write_text(json.dumps(agg, indent=2) + "\n", encoding="utf-8")
    print(f"total_rides={agg['total_rides']} skipped={agg['rows_skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
