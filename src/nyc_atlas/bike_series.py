"""Time-series collection for Citi Bike availability beyond one snapshot.

One snapshot is a point observation; the useful question is how bike and
dock availability at Sam's anchor neighborhoods vary by time of day and day
of week. This module appends a compact record per collection run to a JSONL
series file and summarizes the accumulated series by hour-of-day (local,
America/New_York).

Network access is MANUAL ONLY via the CLI; tests run offline on fixtures.
Each record keeps catchment and denominator definitions with the data so a
later reader cannot mistake a snapshot share for a success probability.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from zoneinfo import ZoneInfo

from .bike_value import fetch_live_analysis

LOCAL_TZ = ZoneInfo("America/New_York")
SERIES_PATH = Path(__file__).resolve().parents[2] / "data" / "series" / "availability_series.jsonl"

SNAPSHOT_DISCLAIMER = (
    "snapshot share of docked capacity at collection time; a point "
    "observation, not a rider's success probability"
)


def series_record(result: Mapping[str, Any], collected_at: datetime) -> dict[str, Any]:
    """Compact one live-analysis result into a series record."""
    local = collected_at.astimezone(LOCAL_TZ)
    neighborhoods = {}
    for name, row in result.get("neighborhood_availability", {}).items():
        neighborhoods[name] = {
            "bike_availability_pct": row.get("bike_availability_pct"),
            "dock_open_pct": row.get("dock_open_pct"),
            "stations": row.get("stations"),
            "capacity": row.get("capacity"),
        }
    return {
        "collected_at_utc": collected_at.astimezone(timezone.utc).isoformat(),
        "local_date": local.date().isoformat(),
        "local_hour": local.hour,
        "local_weekday": local.strftime("%A"),
        "gbfs_last_updated": result.get("gbfs_last_updated"),
        "catchment": "curated NTA-2020 polygons (geo.NEIGHBORHOOD_NTA_MAP)",
        "denominator": "total capacity at stations in catchment (active or not), snapshot time",
        "metric_meaning": SNAPSHOT_DISCLAIMER,
        "neighborhoods": neighborhoods,
    }


def append_record(series_path: Path, record: Mapping[str, Any]) -> None:
    series_path.parent.mkdir(parents=True, exist_ok=True)
    with series_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def load_series(series_path: Path) -> list[dict[str, Any]]:
    if not series_path.exists():
        return []
    return [json.loads(line) for line in series_path.read_text().splitlines() if line.strip()]


def summarize_by_hour(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Mean/min/max availability per neighborhood per local hour bucket."""
    buckets: dict[tuple[str, int], list[tuple[float, float]]] = {}
    for rec in records:
        hour = rec.get("local_hour")
        if hour is None:
            continue
        for name, vals in rec.get("neighborhoods", {}).items():
            bike = vals.get("bike_availability_pct")
            dock = vals.get("dock_open_pct")
            if bike is None or dock is None:
                continue
            buckets.setdefault((name, int(hour)), []).append((float(bike), float(dock)))
    out: dict[str, Any] = {}
    for (name, hour), pts in sorted(buckets.items()):
        bikes = [p[0] for p in pts]
        docks = [p[1] for p in pts]
        out.setdefault(name, {})[f"{hour:02d}:00"] = {
            "n": len(pts),
            "bike_pct_mean": round(sum(bikes) / len(bikes), 1),
            "bike_pct_min": round(min(bikes), 1),
            "bike_pct_max": round(max(bikes), 1),
            "dock_open_pct_mean": round(sum(docks) / len(docks), 1),
        }
    return out


def collect_once(series_path: Path = SERIES_PATH, output_dir: Path | str = SERIES_PATH.parent) -> dict[str, Any]:
    """MANUAL ONLY: pull live GBFS, append one series record, return it."""
    result = fetch_live_analysis(output_dir)
    record = series_record(result, datetime.now(timezone.utc))
    append_record(series_path, record)
    return record


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Collect one live snapshot (manual; never in tests).")
    parser.add_argument("--summarize", action="store_true", help="Print hour-of-day summary of the accumulated series.")
    parser.add_argument("--series-path", default=str(SERIES_PATH))
    args = parser.parse_args(argv)
    series_path = Path(args.series_path)
    if args.live:
        rec = collect_once(series_path)
        print(f"collected {rec['collected_at_utc']} local_hour={rec['local_hour']} "
              f"neighborhoods={len(rec['neighborhoods'])}")
        return 0
    if args.summarize:
        records = load_series(series_path)
        print(json.dumps(summarize_by_hour(records), indent=2))
        return 0
    parser.error("choose --live or --summarize; tests exercise pure functions offline")


if __name__ == "__main__":
    raise SystemExit(main())
