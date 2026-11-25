#!/usr/bin/env python3
"""MANUAL ONE-SHOT: download, validate and aggregate one historical month.

Usage: PYTHONPATH=src python3 tools/aggregate_historical_month.py YYYYMM

Not part of the automated test path. Streams the published monthly zip,
validates every CSV part against the expected tripdata schema, aggregates
with the offline-tested bike_trips.aggregate_month_zip, writes
results/tripdata_YYYYMM_aggregate.json and deletes the zip. Months whose
schema differs fail loudly instead of being silently used.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from nyc_atlas.bike_trips import aggregate_month_zip

EXPECTED_COLUMNS = [
    "ride_id", "rideable_type", "started_at", "ended_at",
    "start_station_name", "start_station_id", "end_station_name",
    "end_station_id", "start_lat", "start_lng", "end_lat", "end_lng",
    "member_casual",
]

SOURCE_PATTERN = "https://s3.amazonaws.com/tripdata/{month}-citibike-tripdata.zip"


def main() -> None:
    month = sys.argv[1]
    url = SOURCE_PATTERN.format(month=month)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        print(f"downloading {url}", flush=True)
        with urllib.request.urlopen(url) as resp, open(tmp_path, "wb") as out:
            while chunk := resp.read(1 << 22):
                out.write(chunk)
    try:
        zf = zipfile.ZipFile(tmp_path)
        parts = {}
        for name in zf.namelist():
            if not name.endswith(".csv"):
                continue
            with zf.open(name) as fh:
                header = csv.DictReader(io.TextIOWrapper(fh)).fieldnames
            parts[name] = header == EXPECTED_COLUMNS
        if not all(parts.values()):
            raise SystemExit(f"schema mismatch in {month}: {parts}")
        agg = aggregate_month_zip(tmp_path)
        agg["month"] = f"{month[:4]}-{month[4:]}"
        agg["source_zip"] = url
        agg["schema_parts_ok"] = parts
        out = Path(f"results/tripdata_{month}_aggregate.json")
        json.dump(agg, open(out, "w"), indent=1)
        print(json.dumps({k: agg[k] for k in
                          ["total_rides", "rows_skipped",
                           "duplicate_rides_skipped", "by_rider_and_bike"]},
                         indent=1))
        print(f"wrote {out}", flush=True)
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
