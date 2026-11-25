from nyc_atlas.bike_flow import (flow_trip_rows, merge_flow_parts,
                                 top_imbalance)


def row(rid, ssid, esid, started, sname="A", ename="B"):
    return {"ride_id": rid, "start_station_id": ssid,
            "end_station_id": esid, "started_at": started,
            "start_station_name": sname, "end_station_name": ename,
            "start_lat": "40.7", "start_lng": "-74.0",
            "end_lat": "40.8", "end_lng": "-73.9"}


def test_net_flow_counts_both_directions():
    rows = [row("1", "s1", "s2", "2026-10-01 08:15:00"),
            row("2", "s1", "s2", "2026-10-01 09:30:00"),
            row("3", "s2", "s1", "2026-10-01 18:00:00")]
    out = flow_trip_rows(rows, set())
    s1, s2 = out["stations"]["s1"], out["stations"]["s2"]
    assert (s1["departures"], s1["arrivals"], s1["net"]) == (2, 1, 1)
    assert (s2["departures"], s2["arrivals"], s2["net"]) == (1, 2, -1)
    assert s1["am_net"] == 2 and s1["pm_net"] == -1


def test_skips_missing_and_duplicates():
    rows = [row("1", "s1", "s2", "2026-10-01 08:00:00"),
            row("1", "s1", "s2", "2026-10-01 08:00:00"),
            row("", "s1", "", "2026-10-01 08:00:00")]
    out = flow_trip_rows(rows, set())
    assert out["total_rides"] == 1
    assert out["duplicate_rides_skipped"] == 1
    assert out["rows_skipped"] == 1


def test_merge_and_top_imbalance():
    a = flow_trip_rows([row("1", "s1", "s2", "2026-10-01 08:00:00")], set())
    b = flow_trip_rows([row("2", "s1", "s3", "2026-10-02 08:00:00"),
                        row("3", "s3", "s2", "2026-10-02 09:00:00")], set())
    merged = merge_flow_parts([a, b])
    assert merged["stations"]["s1"]["net"] == 2
    top = top_imbalance(merged["stations"], n=2)
    assert top["net_outflow"][0]["station_id"] == "s1"
    assert top["net_inflow"][0]["station_id"] == "s2"


def test_attach_capacity_matches_by_coordinate():
    from nyc_atlas.bike_flow import attach_capacity
    stations = {"s1": {"name": "A", "lat": 40.7000, "lng": -74.0000,
                       "departures": 620, "arrivals": 310, "net": 310,
                       "am_net": 0, "pm_net": 0},
                "s2": {"name": "far", "lat": 41.5, "lng": -75.5,
                       "departures": 1, "arrivals": 1, "net": 0,
                       "am_net": 0, "pm_net": 0}}
    info = {"gbfs1": {"lat": 40.7001, "lon": -73.9999, "capacity": 30}}
    out = attach_capacity(stations, info)
    assert out["matched"] == 1 and out["unmatched"] == 1
    assert stations["s1"]["rides_per_dock_day"] == 1.0
    assert stations["s1"]["net_pct_of_capacity"] == 1033.3
