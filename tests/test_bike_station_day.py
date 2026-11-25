"""Offline fixture tests for station-day aggregation."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from nyc_atlas.bike_station_day import aggregate_station_days, haversine_km, to_rows

HEADER = ("ride_id,rideable_type,started_at,ended_at,start_station_name,start_station_id,"
          "end_station_name,end_station_id,start_lat,start_lng,end_lat,end_lng,member_casual\n")


def _fixture_zip(tmp_path: Path) -> Path:
    rows = [
        "r1,electric_bike,2024-06-28 08:00:00,2024-06-28 08:20:00,Greenpoint Av & Manhattan Av,1,Union Sq,2,40.73,-73.95,40.735,-73.99,member",
        "r2,classic_bike,2024-06-28 09:00:00,2024-06-28 09:10:00,Greenpoint Av & Manhattan Av,1,Union Sq,2,40.73,-73.95,40.735,-73.99,member",
        "r3,classic_bike,2024-06-29 09:00:00,2024-06-29 09:30:00,Greenpoint Av & Manhattan Av,1,Union Sq,2,40.73,-73.95,40.735,-73.99,member",
        "r4,electric_bike,2024-06-28 10:00:00,2024-06-28 10:05:00,Bedford Av & N 7 St,3,Union Sq,2,40.717,-73.956,40.735,-73.99,casual",
        "r2,classic_bike,2024-06-28 09:00:00,2024-06-28 09:10:00,Greenpoint Av & Manhattan Av,1,Union Sq,2,40.73,-73.95,40.735,-73.99,member",  # duplicate ride_id
        "r5,classic_bike,2024-06-28 11:00:00,2024-06-28 11:05:00,,,Union Sq,2,,,,,member",  # no station: skipped
    ]
    path = tmp_path / "fixture.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("202406-citibike-tripdata_1.csv", HEADER + "\n".join(rows) + "\n")
    return path


def test_station_day_counts_and_dedupe(tmp_path):
    agg = aggregate_station_days(_fixture_zip(tmp_path))
    assert agg["total_rides"] == 4
    assert agg["duplicate_rides_skipped"] == 1
    assert agg["rows_skipped"] == 1
    gp = agg["stations"]["Greenpoint Av & Manhattan Av"]
    assert gp["days"]["2024-06-28"]["rides"] == 2
    assert gp["days"]["2024-06-28"]["ebike"] == 1
    assert gp["days"]["2024-06-28"]["duration_min"] == 30.0
    assert gp["days"]["2024-06-29"]["rides"] == 1
    assert gp["first_active"] == "2024-06-28"
    assert gp["last_active"] == "2024-06-29"
    assert gp["lat"] == 40.73 and gp["lng"] == -73.95


def test_distance_proxy_is_haversine_and_labeled(tmp_path):
    agg = aggregate_station_days(_fixture_zip(tmp_path))
    gp = agg["stations"]["Greenpoint Av & Manhattan Av"]
    expected = 3 * haversine_km(40.73, -73.95, 40.735, -73.99)
    assert abs(gp["days"]["2024-06-28"]["distance_km_proxy"]
               + gp["days"]["2024-06-29"]["distance_km_proxy"] - expected) < 0.05
    rows = to_rows(agg)
    assert all("distance_km_proxy" in r for r in rows)
    assert {r["station"] for r in rows} == {"Greenpoint Av & Manhattan Av", "Bedford Av & N 7 St"}
    assert len(rows) == 3  # gp x 2 days + bedford x 1 day
