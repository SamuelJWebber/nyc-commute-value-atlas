from datetime import datetime, timezone

from nyc_atlas.bike_series import series_record, summarize_by_hour


def _result():
    return {
        "gbfs_last_updated": 1795549000,
        "neighborhood_availability": {
            "Park Slope": {"bike_availability_pct": 36.6, "dock_open_pct": 51.3,
                           "stations": 20, "capacity": 500},
        },
    }


def test_series_record_shape_and_localization():
    rec = series_record(_result(), datetime(2026, 11, 24, 20, 0, tzinfo=timezone.utc))
    assert rec["local_date"] == "2026-11-24"
    assert rec["local_hour"] == 15  # EST = UTC-5
    assert rec["local_weekday"] == "Tuesday"
    assert rec["neighborhoods"]["Park Slope"]["capacity"] == 500
    assert "not a rider's success probability" in rec["metric_meaning"]


def test_summarize_by_hour_groups_and_aggregates():
    recs = [
        series_record(_result(), datetime(2026, 11, 23, 20, 0, tzinfo=timezone.utc)),
        series_record(_result(), datetime(2026, 11, 24, 20, 30, tzinfo=timezone.utc)),
    ]
    out = summarize_by_hour(recs)
    bucket = out["Park Slope"]["15:00"]
    assert bucket["n"] == 2
    assert bucket["bike_pct_mean"] == 36.6
    assert bucket["bike_pct_min"] == bucket["bike_pct_max"] == 36.6
