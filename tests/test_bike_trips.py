import csv
import io

from nyc_atlas.bike_trips import aggregate_trip_rows, rollup_by_neighborhood

CSV = """ride_id,rideable_type,started_at,ended_at,start_station_name,start_station_id,end_station_name,end_station_id,start_lat,start_lng,end_lat,end_lng,member_casual
1,classic_bike,2026-10-01 08:15:00,2026-10-01 08:30:00,A,S1,B,S2,40.7,-74.0,40.7,-74.0,member
2,electric_bike,2026-10-01 17:45:00,2026-10-01 18:00:00,A,S1,B,S2,40.7,-74.0,40.7,-74.0,casual
3,classic_bike,2026-10-02 08:20:00,2026-10-02 08:40:00,C,S3,D,S4,40.7,-74.0,40.7,-74.0,member
"""


def test_aggregate_trip_rows():
    agg = aggregate_trip_rows(csv.DictReader(io.StringIO(CSV)))
    assert agg["total_rides"] == 3
    assert agg["by_rider_type"] == {"member": 2, "casual": 1}
    assert agg["by_bike_type"] == {"classic_bike": 2, "electric_bike": 1}
    assert agg["by_start_hour"] == {"8": 2, "17": 1}
    assert agg["by_start_station"]["S1"]["rides"] == 2


def test_rollup_unmatched_station_counted():
    out = rollup_by_neighborhood({"NOPE": {"rides": 7, "lat": float("nan"), "lng": float("nan")}})
    assert out["_unmatched_rides"] == 7


def test_dedup_across_parts():
    rows1 = list(csv.DictReader(io.StringIO(CSV)))
    rows2 = list(csv.DictReader(io.StringIO(CSV)))
    seen = set()
    a1 = aggregate_trip_rows(rows1, seen)
    a2 = aggregate_trip_rows(rows2, seen)
    assert a1["total_rides"] == 3
    assert a2["total_rides"] == 0
    assert a2["duplicate_rides_skipped"] == 3


def test_member_by_bike_breakdown():
    agg = aggregate_trip_rows(csv.DictReader(io.StringIO(CSV)))
    assert agg["by_rider_and_bike"] == {"member|classic_bike": 2, "casual|electric_bike": 1}
    assert agg["timestamp_basis"].startswith("started_at is published local")



def test_duration_stats():
    agg = aggregate_trip_rows(csv.DictReader(io.StringIO(CSV)))
    d = agg["duration"]
    # fixture: member classic 15 min and 20 min; casual ebike 15 min
    assert d["rides_timed"]["member|classic_bike"] == 2
    assert d["rides_timed"]["casual|electric_bike"] == 1
    assert d["histogram_minutes"]["member|classic_bike"] == {"15-30": 2}  # 15.0 and 20.0 min
    assert d["mean_minutes"]["member|classic_bike"] == 17.5
