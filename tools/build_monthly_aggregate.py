"""Build one month's system-wide aggregate (results/tripdata_YYYYMM_aggregate.json).

Wraps nyc_atlas.bike_trips.aggregate_month_zip with the two things the
committed aggregates carry and the plain CLI does not add:

- a schema check of every CSV part against tools/aggregate_historical_month's
  EXPECTED_COLUMNS (modern 2020+ tripdata schema), recorded as
  "schema_parts_ok";
- the metadata keys "month" and "source_zip" that
  src/nyc_atlas/bike_price_usage.py requires when it combines the monthly
  aggregates into results/price_usage_v1.json.

This is the procedure used to build the committed aggregates on
2026-11-25, saved as a script. Run from the repo root:

    PYTHONPATH=src python3 tools/build_monthly_aggregate.py 202410-citibike-tripdata.zip

For a month shipped as a nested member of an annual zip (pre-2024), extract
the member first, e.g.:

    unzip -p 2023-citibike-tripdata.zip 2023-citibike-tripdata/202312-citibike-tripdata.zip > /tmp/td-202312.zip
    PYTHONPATH=src python3 tools/build_monthly_aggregate.py /tmp/td-202312.zip --source-note "2023-citibike-tripdata.zip nested member 202312-citibike-tripdata.zip"
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate_historical_month import EXPECTED_COLUMNS  # noqa: E402

from nyc_atlas.bike_trips import aggregate_month_zip  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("zip_path", help="monthly tripdata zip (or extracted nested member)")
    ap.add_argument("--source-note", default=None,
                    help="provenance note for the source_zip field; defaults to the zip file name")
    ap.add_argument("--output", default=None,
                    help="default: results/tripdata_<YYYYMM>_aggregate.json (month inferred from the file name)")
    args = ap.parse_args()

    name = Path(args.zip_path).stem  # e.g. 202410-citibike-tripdata
    mm = name.split("-")[0]
    assert len(mm) == 6 and mm.isdigit(), f"cannot infer YYYYMM month from {name!r}; rename or edit the script"

    zf = zipfile.ZipFile(args.zip_path)
    parts = {}
    for member in zf.namelist():
        if member.endswith(".csv"):
            with zf.open(member) as fh:
                parts[member] = csv.DictReader(io.TextIOWrapper(fh)).fieldnames == EXPECTED_COLUMNS
    assert parts and all(parts.values()), f"schema check failed: {parts}"

    agg = aggregate_month_zip(Path(args.zip_path))
    agg["month"] = f"{mm[:4]}-{mm[4:]}"
    agg["source_zip"] = args.source_note or Path(args.zip_path).name
    agg["schema_parts_ok"] = True

    out = Path(args.output or f"results/tripdata_{mm}_aggregate.json")
    json.dump(agg, open(out, "w"), indent=1)
    print(f"{mm} total_rides={agg['total_rides']} skipped={agg['rows_skipped']} dupes={agg['duplicate_rides_skipped']} -> {out}")


if __name__ == "__main__":
    main()
