"""Descriptive YoY event study: price increases vs usage and bike-type mix.

Reads the per-month tripdata aggregates (results/tripdata_YYYYMM_aggregate.json)
and emits results/price_usage_v1.json: per-month levels (rides/day by bike
type, shares) and YoY same-month deltas, structured per
docs/price-usage-design.md. Pure functions over loaded JSON so tests run
offline on fixtures. DESCRIPTIVE associations only - no causal claims: YoY
comparison months carry their own price events, prices apply system-wide,
and supply/weather confounds are controlled separately (operating reports,
NOAA) before interpretation.
"""

from __future__ import annotations

import json
from calendar import monthrange
from pathlib import Path
from typing import Any

BIKES = ("classic_bike", "electric_bike")
RIDERS = ("member", "casual")

# Verified price events (docs/price-usage-design.md has sources).
PRICE_EVENTS = [
    {"effective": "2024-01-04", "kind": "per_minute", "member_ebike_nyc": 0.20},
    {"effective": "2024-07-10", "kind": "per_minute", "member_ebike_nyc": 0.24},
    {"effective": "2025-01-06", "kind": "per_minute", "member_ebike_nyc": 0.25},
    {"effective": "2026-01-05", "kind": "per_minute", "member_ebike_nyc": 0.27},
    {"effective": "2026-01-28", "kind": "annual_fee", "annual_usd": 239.0},
]
# Event months are fractional treatment: 2024-01 (A13 effective Jan 4),
# 2024-07 (A14 effective Jul 10), 2025-01 (A15 effective Jan 6), 2026-01
# (A16 Jan 5, A17 Jan 28 - 4 days old rates, 23 days new per-minute rates,
# full stack incl. annual fee only from Jan 28).
FRACTIONAL_TREATMENT_MONTHS = ["2024-01", "2024-07", "2025-01", "2026-01"]


def month_metrics(agg: dict[str, Any]) -> dict[str, Any]:
    """Levels for one month from its aggregate JSON."""
    month = agg["month"]
    year, mon = int(month[:4]), int(month[5:7])
    days = monthrange(year, mon)[1]
    by = agg["by_rider_and_bike"]
    per_group = {f"{r}|{b}": by.get(f"{r}|{b}", 0) for r in RIDERS for b in BIKES}
    total = sum(per_group.values())
    per_bike = {b: per_group[f"member|{b}"] + per_group[f"casual|{b}"] for b in BIKES}
    member_total = per_group["member|classic_bike"] + per_group["member|electric_bike"]
    casual_total = per_group["casual|classic_bike"] + per_group["casual|electric_bike"]

    def share(num: int, den: int) -> float | None:
        return round(num / den, 6) if den else None

    hist = agg.get("duration", {}).get("histogram_minutes", {})
    duration_share_over_15 = {}
    for group, h in hist.items():
        n = sum(h.values())
        over = sum(v for k, v in h.items() if k != "0-15")
        duration_share_over_15[group] = share(over, n)

    return {
        "month": month,
        "days_in_month": days,
        "total_rides": total,
        "rides_per_day": round(total / days, 1),
        "rides_per_day_by_bike": {b: round(per_bike[b] / days, 1) for b in BIKES},
        "rides_by_group": per_group,
        "ebike_share_all": share(per_bike["electric_bike"], total),
        "member_ebike_share": share(per_group["member|electric_bike"], member_total),
        "casual_ebike_share": share(per_group["casual|electric_bike"], casual_total),
        # member_casual is ride-time membership status, NOT plan identity;
        # cannot measure an annual-fee response from it.
        "member_classified_share": share(member_total, total),
        "duration_share_over_15min": duration_share_over_15,
        "fractional_treatment": month in FRACTIONAL_TREATMENT_MONTHS,
        "data_quality": {
            "rows_skipped": agg.get("rows_skipped"),
            "duplicate_rides_skipped": agg.get("duplicate_rides_skipped"),
            "schema_parts_ok": agg.get("schema_parts_ok"),
        },
    }


def _delta(new: float | None, old: float | None) -> float | None:
    if new is None or old is None:
        return None
    return round(new - old, 6)


def yoy_deltas(monthly: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Same-calendar-month deltas between consecutive panel years."""
    out = []
    for month, m in sorted(monthly.items()):
        prev = f"{int(month[:4]) - 1}-{month[5:7]}"
        if prev not in monthly:
            continue
        p = monthly[prev]
        out.append({
            "month": month,
            "baseline_month": prev,
            "rides_per_day_pct_change": (
                round((m["rides_per_day"] - p["rides_per_day"]) / p["rides_per_day"], 6)
                if p["rides_per_day"] else None
            ),
            "member_ebike_share_delta_pp": _delta(m["member_ebike_share"], p["member_ebike_share"]),
            "casual_ebike_share_delta_pp": _delta(m["casual_ebike_share"], p["casual_ebike_share"]),
            "member_classified_share_delta_pp": _delta(
                m["member_classified_share"], p["member_classified_share"]),
            "rides_per_day_delta_by_bike": {
                b: round(m["rides_per_day_by_bike"][b] - p["rides_per_day_by_bike"][b], 1)
                for b in BIKES
            },
            "fractional_treatment": m["fractional_treatment"],
        })
    return out


def _avg(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 6) if vals else None


# Headline windows per design review: pre-event YoY baseline is Sep-Dec
# (2024 -> 2025), post-event headline is Feb-Apr (2025 -> 2026). January
# 2026 is a fractional-treatment transition month (per-min rates Jan 5,
# annual fee Jan 28) and is EXCLUDED from both averages, reported alone.
PRE_EVENT_YOY = ["2025-09", "2025-10", "2025-11", "2025-12"]
POST_EVENT_YOY_HEADLINE = ["2026-02", "2026-03", "2026-04"]
TRANSITION_MONTHS = ["2026-01"]


def headline_summary(yoy: list[dict[str, Any]]) -> dict[str, Any]:
    by_month = {d["month"]: d for d in yoy}

    def window(months: list[str]) -> dict[str, Any]:
        rows = [by_month[m] for m in months if m in by_month]
        return {
            "months": [r["month"] for r in rows],
            "member_ebike_share_delta_pp_avg": _avg(
                [r["member_ebike_share_delta_pp"] for r in rows]),
            "rides_per_day_pct_change_avg": _avg(
                [r["rides_per_day_pct_change"] for r in rows]),
        }

    transition = by_month.get("2026-01")
    return {
        "pre_event_baseline_sep_dec": window(PRE_EVENT_YOY),
        "post_event_headline_feb_apr": window(POST_EVENT_YOY_HEADLINE),
        "transition_month_jan_2026": {
            "note": (
                "Fractional treatment: new per-minute rates from Jan 5, "
                "annual fee from Jan 28; excluded from headline averages."
            ),
            "member_ebike_share_delta_pp": (
                transition["member_ebike_share_delta_pp"] if transition else None),
            "rides_per_day_pct_change": (
                transition["rides_per_day_pct_change"] if transition else None),
        },
    }


def build_panel(
    aggregates: list[dict[str, Any]],
    weather: dict[str, Any] | None = None,
    supply: dict[str, Any] | None = None,
) -> dict[str, Any]:
    monthly = {a["month"]: month_metrics(a) for a in aggregates}
    yoy = yoy_deltas(monthly)
    completeness = {
        m["month"]: {
            "group_sum_equals_total": (
                sum(m["rides_by_group"].values()) == m["total_rides"]),
            "rows_skipped_pct_of_rows": (
                round(100 * (m["data_quality"]["rows_skipped"] or 0)
                      / (m["total_rides"] + (m["data_quality"]["rows_skipped"] or 0)), 4)),
            "schema_parts_ok": m["data_quality"]["schema_parts_ok"],
        }
        for m in monthly.values()
    }
    return {
        "design": "docs/price-usage-design.md",
        "interpretation": (
            "Descriptive YoY event study. Comparison months carry their own "
            "price events (treated baselines, not untreated controls); prices "
            "apply system-wide; ebike share shifts can reflect fleet mix and "
            "rider-base growth, not individual switching; member_casual is "
            "ride-time status, not plan identity. Weather (NOAA Central Park) "
            "and supply (monthly operating reports) covariates are attached "
            "per month and must be read alongside every usage-level change."
        ),
        "price_events": PRICE_EVENTS,
        "fractional_treatment_months": FRACTIONAL_TREATMENT_MONTHS,
        "months": monthly,
        "yoy": yoy,
        "headline": headline_summary(yoy),
        "completeness": completeness,
        "weather_central_park": weather,
        "operating_report_supply": supply,
    }


def load_panel(results_dir: Path, months: list[str]) -> dict[str, Any]:
    aggregates = []
    for month in months:
        path = results_dir / f"tripdata_{month.replace('-', '')}_aggregate.json"
        aggregates.append(json.load(open(path)))
    weather = supply = None
    wpath = results_dir / "weather_central_park_monthly.json"
    spath = results_dir / "operating_reports_supply.json"
    if wpath.exists():
        weather = json.load(open(wpath))
    if spath.exists():
        supply = json.load(open(spath))
    return build_panel(aggregates, weather=weather, supply=supply)


V1_MONTHS = [
    "2022-12",
    "2023-02", "2023-03", "2023-04", "2023-05", "2023-06",
    "2023-07", "2023-08", "2023-09",
    "2023-12",
    "2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06",
    "2024-07", "2024-08",
    "2024-09", "2024-10", "2024-11", "2024-12",
    "2025-01", "2025-02", "2025-03", "2025-04",
    "2025-09", "2025-10", "2025-11", "2025-12",
    "2026-01", "2026-02", "2026-03", "2026-04",
    "2026-10",
]

if __name__ == "__main__":
    panel = load_panel(Path("results"), V1_MONTHS)
    out = Path("results/price_usage_v1.json")
    json.dump(panel, open(out, "w"), indent=1)
    print(f"wrote {out} ({len(panel['months'])} months, {len(panel['yoy'])} YoY pairs)")
