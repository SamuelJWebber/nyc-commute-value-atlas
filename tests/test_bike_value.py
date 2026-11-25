"""Offline tests for bike_value: pure aggregation and statistics only."""

from __future__ import annotations

import math

from nyc_atlas.bike_value import (
    aggregate_by_neighborhood,
    availability_vs_rent,
    linregress,
    pearson,
    per_station_rows,
)
from nyc_atlas.geo import NtaPolygon

# Unit square covering lon/lat in [0, 1] mapped to one NTA code.
SQUARE = [[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.0, 0.0)]]
POLYS = [NtaPolygon("XX01", "Test NTA", "TestBoro", [SQUARE])]
CODE_MAP = {"XX01": "TestHood"}

INFO = {
    "data": {
        "stations": [
            {"station_id": "s1", "lon": 0.5, "lat": 0.5, "capacity": 10},
            {"station_id": "s2", "lon": 0.6, "lat": 0.6, "capacity": 20},
            {"station_id": "s3", "lon": 5.0, "lat": 5.0, "capacity": 30},  # outside
        ]
    }
}
STATUS = {
    "data": {
        "stations": [
            {"station_id": "s1", "is_installed": 1, "is_renting": 1, "is_returning": 1,
             "num_bikes_available": 4, "num_ebikes_available": 1, "num_docks_available": 6},
            {"station_id": "s2", "is_installed": 1, "is_renting": 1, "is_returning": 1,
             "num_bikes_available": 0, "num_ebikes_available": 0, "num_docks_available": 20},
            {"station_id": "s3", "is_installed": 1, "is_renting": 1, "is_returning": 1,
             "num_bikes_available": 9, "num_ebikes_available": 2, "num_docks_available": 21},
        ]
    }
}


def test_per_station_rows_join_and_flags():
    rows = {r["station_id"]: r for r in per_station_rows(INFO, STATUS)}
    assert rows["s1"]["balanced"] is True
    assert rows["s1"]["ebikes_available"] == 1
    assert rows["s2"]["empty"] is True and rows["s2"]["balanced"] is False
    assert rows["s2"]["full"] is False


def test_aggregate_by_neighborhood_rolls_up_and_skips_outside():
    agg = aggregate_by_neighborhood(
        per_station_rows(INFO, STATUS), polygons=POLYS, code_to_neighborhood=CODE_MAP
    )
    a = agg["TestHood"]
    assert a["stations"] == 2 and a["capacity"] == 30
    assert a["bikes_available"] == 4 and a["docks_available"] == 26
    assert a["empty_stations"] == 1 and a["balanced_stations"] == 1
    assert a["bike_availability_pct"] == round(4 / 30 * 100, 2)
    assert a["balanced_station_pct"] == 50.0


def test_pearson_perfect_and_degenerate():
    assert abs(pearson([1, 2, 3], [2, 4, 6]) - 1.0) < 1e-12
    assert abs(pearson([1, 2, 3], [6, 4, 2]) + 1.0) < 1e-12
    assert math.isnan(pearson([1, 1, 1], [2, 3, 4]))
    assert math.isnan(pearson([1], [2]))


def test_linregress_known_line():
    slope, intercept = linregress([0, 1, 2, 3], [1, 3, 5, 7])
    assert abs(slope - 2.0) < 1e-12 and abs(intercept - 1.0) < 1e-12


def test_availability_vs_rent_residuals():
    avail = {
        n: {"capacity": 10, "bike_availability_pct": v, "balanced_station_pct": v}
        for n, v in {"A": 10.0, "B": 20.0, "C": 30.0}.items()
    }
    rents = {"A": 1000, "B": 2000, "C": 3000}
    out = availability_vs_rent(avail, rents)
    assert out["n_neighborhoods"] == 3
    assert out["pearson_r"] == 1.0
    assert all(row["residual"] == 0.0 for row in out["most_under_served"])
