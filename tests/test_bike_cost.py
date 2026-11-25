"""Offline tests for the counterfactual ride-cost model."""

import math

import pytest

from nyc_atlas.bike_cost import (CASUAL_BASE, MEMBER_EBIKE_CAP, ceil_minutes,
                                 casual_cost, cost_trip_rows, member_cost,
                                 ride_cost)


class TestCeilMinutes:
    def test_rounds_up(self):
        assert ceil_minutes(10.01) == 11
        assert ceil_minutes(29.5) == 30

    def test_exact_minutes_unchanged(self):
        assert ceil_minutes(30.0) == 30

    def test_negative_clamped(self):
        assert ceil_minutes(-1) == 0


class TestMemberCost:
    def test_classic_within_included_free(self):
        assert member_cost(45, "classic_bike", False) == 0.0
        assert member_cost(12.3, "classic_bike", True) == 0.0

    def test_classic_overage(self):
        # 50.2 min -> 51 billable, 6 beyond the 45 included
        assert member_cost(50.2, "classic_bike", False) == pytest.approx(6 * 0.27)

    def test_ebike_per_minute(self):
        assert member_cost(10, "electric_bike", False) == pytest.approx(10 * 0.27)

    def test_ebike_manhattan_cap_binds(self):
        # 30 billable min * 0.27 = 8.10 > 5.40 cap, <=45 min, touches Manhattan
        assert member_cost(30, "electric_bike", True) == MEMBER_EBIKE_CAP

    def test_ebike_cap_needs_manhattan(self):
        assert member_cost(30, "electric_bike", False) == pytest.approx(30 * 0.27)

    def test_ebike_cap_needs_under_45(self):
        assert member_cost(60, "electric_bike", True) == pytest.approx(60 * 0.27)

    def test_ebike_under_cap_unchanged(self):
        assert member_cost(10, "electric_bike", True) == pytest.approx(10 * 0.27)


class TestCasualCost:
    def test_classic_base_includes_30(self):
        assert casual_cost(30, "classic_bike") == CASUAL_BASE
        assert casual_cost(5, "classic_bike") == CASUAL_BASE

    def test_classic_overage(self):
        assert casual_cost(40.1, "classic_bike") == pytest.approx(
            CASUAL_BASE + 11 * 0.41)

    def test_ebike_base_plus_per_minute(self):
        assert casual_cost(10, "electric_bike") == pytest.approx(
            CASUAL_BASE + 10 * 0.41)


class TestRideCost:
    def test_dispatch(self):
        assert ride_cost(10, "classic_bike", True, False) == 0.0
        assert ride_cost(10, "classic_bike", False, False) == CASUAL_BASE


class TestCostTripRows:
    ROWS = [
        {"started_at": "2026-10-01 08:00:00", "ended_at": "2026-10-01 08:10:00",
         "member_casual": "member", "rideable_type": "classic_bike",
         "start_lng": "-73.9855", "start_lat": "40.7580",
         "end_lng": "-73.9900", "end_lat": "40.7500"},
        {"started_at": "2026-10-01 09:00:00", "ended_at": "2026-10-01 09:30:00",
         "member_casual": "casual", "rideable_type": "electric_bike",
         "start_lng": "-73.9855", "start_lat": "40.7580",
         "end_lng": "-73.9500", "end_lat": "40.7081"},
        {"started_at": "2026-10-01 10:00:00", "ended_at": "",
         "member_casual": "member", "rideable_type": "classic_bike",
         "start_lng": "-73.9855", "start_lat": "40.7580",
         "end_lng": "-73.9900", "end_lat": "40.7500"},
    ]

    def test_aggregates_and_skips_bad_durations(self):
        result = cost_trip_rows(self.ROWS, lambda lng, lat: "Manhattan")
        assert result["rides"] == 2
        assert result["skipped"] == 1
        g = result["groups"]["member|classic_bike"]
        assert g["rides"] == 1
        assert g["member_cost_total"] == 0.0
        g2 = result["groups"]["casual|electric_bike"]
        assert g2["casual_cost_total"] == pytest.approx(CASUAL_BASE + 30 * 0.41)
        # Manhattan flag came from the borough_of stub
        assert result["manhattan_touching_rides"] == 2
        # own-plan fees: member classic 10 min = 0, casual ebike 30 min
        assert result["own_plan_fees_total_usd"] == pytest.approx(
            CASUAL_BASE + 30 * 0.41)

    def test_missing_coordinates_still_costed(self):
        rows = [{"started_at": "2026-10-01 08:00:00",
                 "ended_at": "2026-10-01 08:20:00",
                 "member_casual": "member", "rideable_type": "electric_bike",
                 "start_lng": "", "start_lat": "", "end_lng": "", "end_lat": ""}]
        result = cost_trip_rows(rows, lambda lng, lat: None)
        assert result["rides"] == 1
        assert result["manhattan_touching_rides"] == 0


class TestNeighborhoodRollup:
    def test_rollup_by_start_neighborhood(self):
        rows = [
            {"started_at": "2026-10-01 08:00:00", "ended_at": "2026-10-01 08:10:00",
             "member_casual": "member", "rideable_type": "electric_bike",
             "start_lng": "-73.9855", "start_lat": "40.7580",
             "end_lng": "-73.9900", "end_lat": "40.7500"},
            {"started_at": "2026-10-01 09:00:00", "ended_at": "2026-10-01 09:20:00",
             "member_casual": "casual", "rideable_type": "classic_bike",
             "start_lng": "-73.9855", "start_lat": "40.7580",
             "end_lng": "-73.9900", "end_lat": "40.7500"},
        ]
        result = cost_trip_rows(rows, lambda lng, lat: "Manhattan",
                                neighborhood_of=lambda lng, lat: "Midtown")
        h = result["neighborhoods"]["Midtown"]
        assert h["rides"] == 2
        assert h["ebike_rides"] == 1
        assert h["casual_rides"] == 1
        # member ebike 10 min Manhattan = 2.70; casual classic 20 min = 4.99
        assert h["own_plan_fees_total"] == pytest.approx(2.70 + 4.99, abs=0.01)

    def test_rollup_absent_without_callable(self):
        rows = [{"started_at": "2026-10-01 08:00:00",
                 "ended_at": "2026-10-01 08:10:00",
                 "member_casual": "member", "rideable_type": "classic_bike",
                 "start_lng": "-73.9855", "start_lat": "40.7580",
                 "end_lng": "-73.9900", "end_lat": "40.7500"}]
        assert "neighborhoods" not in cost_trip_rows(rows, lambda lng, lat: None)


class TestSubwayComparison:
    def test_own_plan_le_subway_share(self):
        rows = [
            # member classic 10 min -> $0 <= $3
            {"started_at": "2026-10-01 08:00:00", "ended_at": "2026-10-01 08:10:00",
             "member_casual": "member", "rideable_type": "classic_bike",
             "start_lng": "", "start_lat": "", "end_lng": "", "end_lat": ""},
            # casual ebike 10 min -> 4.99 + 4.10 = $9.09 > $3
            {"started_at": "2026-10-01 09:00:00", "ended_at": "2026-10-01 09:10:00",
             "member_casual": "casual", "rideable_type": "electric_bike",
             "start_lng": "", "start_lat": "", "end_lng": "", "end_lat": ""},
        ]
        result = cost_trip_rows(rows, lambda lng, lat: None)
        assert result["groups"]["member|classic_bike"]["own_plan_le_subway_share"] == 1.0
        assert result["groups"]["casual|electric_bike"]["own_plan_le_subway_share"] == 0.0
