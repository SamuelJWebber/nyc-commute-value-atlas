"""Documented live fetchers for public NYC/MTA Socrata and Citi Bike GBFS endpoints.

IMPORTANT:
- This module is NEVER called during pytest execution. All unit tests exercise pure
  query builders, response parsers, and snapshot writers offline.
- Only strictly public, redistributable datasets are queried. No proprietary APIs,
  credentials, or personal email addresses appear in headers or outputs.
- Set optional `NYC_OPEN_DATA_APP_TOKEN` in the environment to raise Socrata throttle
  limits when running live pulls manually.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER_AGENT = (
    "nyc-commute-value-atlas/0.2.0 "
    "(+https://github.com/SamuelJWebber/nyc-commute-value-atlas)"
)


@dataclass(frozen=True)
class PublicEndpointSpec:
    """Metadata describing one public, redistributable upstream dataset."""

    key: str
    name: str
    portal: str
    domain: str
    resource_id: str
    base_url: str
    license_note: str


PUBLIC_ENDPOINTS: dict[str, PublicEndpointSpec] = {
    "mta_wait_assessment": PublicEndpointSpec(
        key="mta_wait_assessment",
        name="MTA Subway Wait Assessment: Beginning 2015",
        portal="NY State Open Data",
        domain="data.ny.gov",
        resource_id="s666-h6b7",
        base_url="https://data.ny.gov/resource/s666-h6b7.json",
        license_note="Public NY State Open Data (MTA Open Data terms).",
    ),
    "mta_major_incidents": PublicEndpointSpec(
        key="mta_major_incidents",
        name="MTA Subway Major Incidents: Beginning 2015",
        portal="NY State Open Data",
        domain="data.ny.gov",
        resource_id="ereg-mcvp",
        base_url="https://data.ny.gov/resource/ereg-mcvp.json",
        license_note="Public NY State Open Data (MTA Open Data terms).",
    ),
    "nyc_311": PublicEndpointSpec(
        key="nyc_311",
        name="NYC 311 Service Requests from 2020 to Present",
        portal="NYC Open Data",
        domain="data.cityofnewyork.us",
        resource_id="erm2-nwe9",
        base_url="https://data.cityofnewyork.us/resource/erm2-nwe9.json",
        license_note="Public NYC Open Data (NYC.gov Terms of Use).",
    ),
    "citibike_station_info": PublicEndpointSpec(
        key="citibike_station_info",
        name="Citi Bike GBFS Station Information",
        portal="Citi Bike Public GBFS",
        domain="gbfs.citibikenyc.com",
        resource_id="station_information",
        base_url="https://gbfs.citibikenyc.com/gbfs/en/station_information.json",
        license_note="Public Citi Bike System Data / GBFS feed.",
    ),
    "citibike_station_status": PublicEndpointSpec(
        key="citibike_station_status",
        name="Citi Bike GBFS Station Status",
        portal="Citi Bike Public GBFS",
        domain="gbfs.citibikenyc.com",
        resource_id="station_status",
        base_url="https://gbfs.citibikenyc.com/gbfs/en/station_status.json",
        license_note="Public Citi Bike System Data / GBFS feed.",
    ),
}

TRACKED_311_CATEGORIES: dict[str, tuple[str, ...]] = {
    "noise": (
        "Noise - Residential",
        "Noise - Street/Sidewalk",
        "Noise - Commercial",
        "Noise - Vehicle",
    ),
    "heat": ("HEAT/HOT WATER",),
    "construction": (
        "Building/Use",
        "General Construction/Plumbing",
        "Noise - Construction",
    ),
}


def build_socrata_url(
    domain: str,
    resource_id: str,
    params: Mapping[str, str | int] | None = None,
) -> str:
    """Build a deterministic Socrata SODA JSON query URL."""
    base = f"https://{domain}/resource/{resource_id}.json"
    if not params:
        return base
    ordered = sorted((str(k), str(v)) for k, v in params.items())
    return f"{base}?{urlencode(ordered)}"


def build_mta_wait_assessment_url(
    *,
    start_month: str = "2025-01-01",
    limit: int = 5000,
) -> str:
    """Build SoQL query for MTA Subway Wait Assessment (`s666-h6b7`)."""
    return build_socrata_url(
        "data.ny.gov",
        "s666-h6b7",
        {
            "$where": f"month >= '{start_month}T00:00:00.000'",
            "$order": "month DESC",
            "$limit": limit,
        },
    )


def build_mta_major_incidents_url(
    *,
    start_month: str = "2025-01-01",
    limit: int = 5000,
) -> str:
    """Build SoQL query for MTA Subway Major Incidents (`ereg-mcvp`)."""
    return build_socrata_url(
        "data.ny.gov",
        "ereg-mcvp",
        {
            "$where": f"month >= '{start_month}T00:00:00.000'",
            "$order": "month DESC",
            "$limit": limit,
        },
    )


def build_nyc_311_summary_url(
    *,
    since_iso: str = "2025-01-01T00:00:00.000",
    limit: int = 5000,
) -> str:
    """Build aggregated SoQL query for NYC 311 quality-of-life complaints (`erm2-nwe9`)."""
    quoted_types = ", ".join(
        f"'{ctype}'"
        for group in TRACKED_311_CATEGORIES.values()
        for ctype in group
    )
    return build_socrata_url(
        "data.cityofnewyork.us",
        "erm2-nwe9",
        {
            "$select": "borough, incident_zip, complaint_type, count(*) AS total_count",
            "$where": (
                f"created_date >= '{since_iso}' "
                f"AND complaint_type in ({quoted_types})"
            ),
            "$group": "borough, incident_zip, complaint_type",
            "$order": "total_count DESC",
            "$limit": limit,
        },
    )


def build_request_headers(*, app_token: str | None = None) -> dict[str, str]:
    """Return honest HTTP headers for public open-data requests."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    token = app_token if app_token is not None else os.environ.get("NYC_OPEN_DATA_APP_TOKEN")
    if token:
        headers["X-App-Token"] = token
    return headers


def fetch_json(
    url: str,
    *,
    timeout: float = 20.0,
    app_token: str | None = None,
    opener: Callable[..., Any] | None = None,
) -> Any:
    """Fetch and decode JSON from a public HTTP endpoint."""
    req = Request(url, headers=build_request_headers(app_token=app_token))
    open_fn = opener or urlopen
    with open_fn(req, timeout=timeout) as resp:
        raw = resp.read()
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    return json.loads(raw)


def summarize_mta_wait_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Average MTA Wait Assessment (%) per subway line.

    Handles both percentage strings/floats in [0, 100] and fractional values in [0, 1].
    """
    totals: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        line = str(row.get("line") or row.get("subway_line") or "").strip().upper()
        val_raw = row.get("wait_assessment")
        if not line or val_raw is None:
            continue
        try:
            val = float(val_raw)
        except (TypeError, ValueError):
            continue
        pct = val * 100.0 if 0.0 <= val <= 1.0 else val
        totals[line].append(pct)
    return {
        line: round(sum(vals) / len(vals), 2)
        for line, vals in sorted(totals.items())
        if vals
    }


def summarize_mta_incident_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Sum MTA Subway Major Incident counts per subway line."""
    totals: dict[str, int] = defaultdict(int)
    for row in rows:
        line = str(row.get("line") or row.get("subway_line") or "").strip().upper()
        count_raw = row.get("count", row.get("incidents"))
        if not line or count_raw is None:
            continue
        try:
            count = int(float(count_raw))
        except (TypeError, ValueError):
            continue
        totals[line] += count
    return dict(sorted(totals.items()))


def summarize_311_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """Aggregate NYC 311 grouped rows into noise/heat/construction buckets by borough."""
    lookup: dict[str, str] = {
        ctype.upper(): bucket
        for bucket, ctypes in TRACKED_311_CATEGORIES.items()
        for ctype in ctypes
    }
    by_borough: dict[str, dict[str, int]] = {}
    for row in rows:
        borough = str(row.get("borough") or "UNKNOWN").strip().title()
        ctype = str(row.get("complaint_type") or "").strip().upper()
        bucket = lookup.get(ctype)
        if bucket is None:
            continue
        try:
            cnt = int(float(row.get("total_count", 1)))
        except (TypeError, ValueError):
            continue
        entry = by_borough.setdefault(
            borough, {"noise": 0, "heat": 0, "construction": 0, "total": 0}
        )
        entry[bucket] += cnt
        entry["total"] += cnt
    return dict(sorted(by_borough.items()))


def summarize_citibike_gbfs(
    station_info: Mapping[str, Any],
    station_status: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute system-wide dock reliability from Citi Bike GBFS info + status feeds.

    A station is counted as balanced/reliable at snapshot time if it is active
    (`is_installed == 1`, `is_renting == 1`, `is_returning == 1`) and has at least
    one available bike AND at least one available dock.
    """
    info_stations = station_info.get("data", {}).get("stations", [])
    status_stations = station_status.get("data", {}).get("stations", [])
    known_ids = {str(s["station_id"]) for s in info_stations if "station_id" in s}

    active_count = 0
    balanced_count = 0
    total_bikes = 0
    total_docks = 0
    for st in status_stations:
        sid = str(st.get("station_id", ""))
        if known_ids and sid not in known_ids:
            continue
        is_active = (
            int(st.get("is_installed", 0)) == 1
            and int(st.get("is_renting", 0)) == 1
            and int(st.get("is_returning", 0)) == 1
        )
        if not is_active:
            continue
        bikes = int(st.get("num_bikes_available", 0))
        docks = int(st.get("num_docks_available", 0))
        active_count += 1
        total_bikes += bikes
        total_docks += docks
        if bikes > 0 and docks > 0:
            balanced_count += 1

    balanced_pct = (balanced_count / active_count * 100.0) if active_count else 0.0
    return {
        "last_updated": station_status.get("last_updated"),
        "known_stations": len(known_ids),
        "active_stations": active_count,
        "balanced_stations": balanced_count,
        "balanced_dock_pct": round(balanced_pct, 2),
        "total_bikes_available": total_bikes,
        "total_docks_available": total_docks,
    }


def write_dated_snapshot(
    output_dir: Path | str,
    payload: Mapping[str, Any],
    *,
    snapshot_date: str | None = None,
    prefix: str = "nyc_live_snapshot",
) -> Path:
    """Write a deterministic, dated JSON snapshot file with provenance metadata."""
    now_utc = datetime.now(timezone.utc)
    date_tag = snapshot_date or now_utc.strftime("%Y-%m-%d")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{prefix}_{date_tag}.json"
    envelope = {
        "schema_version": "0.2.0",
        "provenance": "live-public-api-snapshot",
        "snapshot_date": date_tag,
        "fetched_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user_agent": USER_AGENT,
        "endpoints": {k: v.base_url for k, v in PUBLIC_ENDPOINTS.items()},
        "data": dict(payload),
    }
    out_path.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out_path


def fetch_live_snapshot(
    output_dir: Path | str,
    *,
    start_month: str = "2025-01-01",
    since_311: str = "2025-01-01T00:00:00.000",
    snapshot_date: str | None = None,
    opener: Callable[..., Any] | None = None,
) -> Path:
    """Pull live public MTA, NYC 311, and Citi Bike GBFS feeds into a dated JSON file."""
    wait_rows = fetch_json(build_mta_wait_assessment_url(start_month=start_month), opener=opener)
    inc_rows = fetch_json(build_mta_major_incidents_url(start_month=start_month), opener=opener)
    nyc311_rows = fetch_json(build_nyc_311_summary_url(since_iso=since_311), opener=opener)
    cb_info = fetch_json(PUBLIC_ENDPOINTS["citibike_station_info"].base_url, opener=opener)
    cb_status = fetch_json(PUBLIC_ENDPOINTS["citibike_station_status"].base_url, opener=opener)

    summary_payload = {
        "mta_wait_assessment_by_line": summarize_mta_wait_rows(wait_rows),
        "mta_major_incidents_by_line": summarize_mta_incident_rows(inc_rows),
        "nyc_311_by_borough": summarize_311_rows(nyc311_rows),
        "citibike_gbfs_summary": summarize_citibike_gbfs(cb_info, cb_status),
    }
    return write_dated_snapshot(output_dir, summary_payload, snapshot_date=snapshot_date)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch dated public snapshots from MTA Open Data, NYC 311, and Citi Bike GBFS."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("data/snapshots"),
        help="Directory where the dated JSON snapshot will be written.",
    )
    parser.add_argument(
        "--start-month",
        default="2025-01-01",
        help="Earliest YYYY-MM-DD month to query from MTA Socrata feeds.",
    )
    parser.add_argument(
        "--since-311",
        default="2025-01-01T00:00:00.000",
        help="Earliest ISO timestamp to query from NYC 311 Socrata feed.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print resolved public endpoint URLs without performing network requests.",
    )
    args = parser.parse_args(argv)

    urls = {
        "mta_wait_assessment": build_mta_wait_assessment_url(start_month=args.start_month),
        "mta_major_incidents": build_mta_major_incidents_url(start_month=args.start_month),
        "nyc_311": build_nyc_311_summary_url(since_iso=args.since_311),
        "citibike_station_info": PUBLIC_ENDPOINTS["citibike_station_info"].base_url,
        "citibike_station_status": PUBLIC_ENDPOINTS["citibike_station_status"].base_url,
    }
    if args.dry_run:
        print(json.dumps({"user_agent": USER_AGENT, "urls": urls}, indent=2))
        return 0

    out_path = fetch_live_snapshot(
        args.out_dir,
        start_month=args.start_month,
        since_311=args.since_311,
    )
    print(f"Wrote live public snapshot: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
