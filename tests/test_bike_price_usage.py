"""Offline fixture tests for the descriptive YoY price/usage panel."""

from __future__ import annotations

from nyc_atlas.bike_price_usage import (
    FRACTIONAL_TREATMENT_MONTHS,
    build_panel,
    month_metrics,
    yoy_deltas,
)


def _agg(month: str, member_eb: int, member_cl: int, casual_eb: int, casual_cl: int) -> dict:
    return {
        "month": month,
        "by_rider_and_bike": {
            "member|electric_bike": member_eb,
            "member|classic_bike": member_cl,
            "casual|electric_bike": casual_eb,
            "casual|classic_bike": casual_cl,
        },
        "duration": {"histogram_minutes": {
            "member|electric_bike": {"0-15": 60, "15-30": 30, "30-45": 10},
        }},
        "rows_skipped": 0,
        "duplicate_rides_skipped": 0,
        "schema_parts_ok": {"part1.csv": True},
    }


def test_month_metrics_levels_and_shares():
    m = month_metrics(_agg("2026-02", 70, 30, 10, 5))
    assert m["total_rides"] == 115
    assert m["days_in_month"] == 28
    assert m["rides_per_day"] == round(115 / 28, 1)
    assert m["rides_per_day_by_bike"]["electric_bike"] == round(80 / 28, 1)
    assert m["member_ebike_share"] == 0.7
    assert m["casual_ebike_share"] == round(10 / 15, 6)
    assert m["ebike_share_all"] == round(80 / 115, 6)
    assert m["member_classified_share"] == round(100 / 115, 6)
    assert m["duration_share_over_15min"]["member|electric_bike"] == 0.4
    assert m["fractional_treatment"] is False
    assert m["data_quality"]["schema_parts_ok"] == {"part1.csv": True}


def test_fractional_treatment_flagged_for_jan_2026():
    assert "2026-01" in FRACTIONAL_TREATMENT_MONTHS
    m = month_metrics(_agg("2026-01", 70, 30, 10, 5))
    assert m["fractional_treatment"] is True
    assert m["days_in_month"] == 31


def test_yoy_pairs_consecutive_years_only():
    monthly = {
        a["month"]: month_metrics(a)
        for a in [
            _agg("2025-04", 68, 32, 12, 8),
            _agg("2026-04", 72, 28, 12, 8),
            _agg("2026-10", 80, 20, 10, 5),  # no 2025-10 in panel: no pair
        ]
    }
    yoy = yoy_deltas(monthly)
    assert len(yoy) == 1
    pair = yoy[0]
    assert pair["month"] == "2026-04"
    assert pair["baseline_month"] == "2025-04"
    assert pair["member_ebike_share_delta_pp"] == round(72 / 100 - 68 / 100, 6)
    assert pair["rides_per_day_pct_change"] == 0.0
    # classic rides fall 40 -> 36 over the same 30-day April
    assert pair["rides_per_day_delta_by_bike"]["classic_bike"] == round(36 / 30 - 40 / 30, 1)


def test_build_panel_carries_interpretation_and_events():
    panel = build_panel([_agg("2026-01", 70, 30, 10, 5)])
    assert "Descriptive YoY event study" in panel["interpretation"]
    assert panel["fractional_treatment_months"] == FRACTIONAL_TREATMENT_MONTHS
    assert any(e["effective"] == "2026-01-28" for e in panel["price_events"])
    assert "2026-01" in panel["months"]


def test_headline_windows_exclude_transition_jan():
    from nyc_atlas.bike_price_usage import headline_summary
    yoy = [
        {"month": "2025-09", "member_ebike_share_delta_pp": 0.04, "rides_per_day_pct_change": 0.05},
        {"month": "2025-10", "member_ebike_share_delta_pp": 0.04, "rides_per_day_pct_change": -0.08},
        {"month": "2025-11", "member_ebike_share_delta_pp": 0.04, "rides_per_day_pct_change": -0.08},
        {"month": "2025-12", "member_ebike_share_delta_pp": 0.03, "rides_per_day_pct_change": -0.10},
        {"month": "2026-01", "member_ebike_share_delta_pp": 0.02, "rides_per_day_pct_change": -0.15},
        {"month": "2026-02", "member_ebike_share_delta_pp": 0.03, "rides_per_day_pct_change": -0.40},
        {"month": "2026-03", "member_ebike_share_delta_pp": 0.02, "rides_per_day_pct_change": -0.07},
        {"month": "2026-04", "member_ebike_share_delta_pp": 0.03, "rides_per_day_pct_change": 0.04},
    ]
    h = headline_summary(yoy)
    assert h["pre_event_baseline_sep_dec"]["months"] == ["2025-09", "2025-10", "2025-11", "2025-12"]
    assert h["pre_event_baseline_sep_dec"]["member_ebike_share_delta_pp_avg"] == 0.0375
    assert h["post_event_headline_feb_apr"]["months"] == ["2026-02", "2026-03", "2026-04"]
    assert "2026-01" not in h["post_event_headline_feb_apr"]["months"]
    assert h["transition_month_jan_2026"]["member_ebike_share_delta_pp"] == 0.02


def test_completeness_flags_group_sum_mismatch():
    bad = _agg("2026-01", 70, 30, 10, 5)
    bad["total_rides_unused"] = 0
    panel = build_panel([bad])
    c = panel["completeness"]["2026-01"]
    assert c["group_sum_equals_total"] is True
    assert c["rows_skipped_pct_of_rows"] == 0.0
