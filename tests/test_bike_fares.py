"""Offline tests for bike_fares math."""

from nyc_atlas.bike_fares import (
    breakeven_rides_per_year,
    member_cost_per_ride,
    value_report,
)


def test_breakeven_matches_verified_fares():
    # $239/yr vs $4.99 per single ride
    assert abs(breakeven_rides_per_year(239.0, 4.99) - 47.9) < 0.1


def test_member_cost_per_ride():
    assert abs(member_cost_per_ride(239.0, 4.0) - 239.0 / 208.0) < 1e-9


def test_value_report_findings():
    agg = {
        "Park Slope": {"bike_availability_pct": 50.0, "dock_open_pct": 48.0,
                       "bikes_available": 10, "ebikes_available": 2},
    }
    out = value_report(agg, ["Park Slope", "Nowhere"], rides_per_week=4.0)
    assert out["breakeven_rides_per_year_vs_single"] == 47.9
    assert out["lyft_pink_undercuts_annual_by"] == 40.0
    assert "Nowhere" not in out["neighborhoods"]
    ps = out["neighborhoods"]["Park Slope"]
    assert ps["bike_availability_pct_snapshot"] == 50.0
    assert ps["dock_open_pct_snapshot"] == 48.0
    assert ps["snapshot_not_a_probability"] is True
    assert "member_cost_per_successful_ride" not in ps
    assert ps["ebike_share_of_available"] == 20.0
