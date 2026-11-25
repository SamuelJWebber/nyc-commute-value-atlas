"""Citi Bike fare/value analysis: is the price low given real availability?

Extends the value-for-money question (raised 2026-11-21: "prove citibike
prices are actually low and not to high") with the availability angle he
added 2026-11-24: what the fares buy depends on whether bikes and docks are
actually available where he rides.

Fare constants were verified against https://citibikenyc.com/pricing on
2026-11-24; re-fetch before relying on them later. All math here is pure and
offline-tested; availability inputs come from bike_value snapshots.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .bike_value import OUTSIDE_KEY

FARE_SOURCE_URL = "https://citibikenyc.com/pricing"
FARE_VERIFIED_DATE = "2026-11-25"

# Announced 2026-11-23 (NYC Mayor's Office release, "Mayor Mamdani and Lyft
# Cap Citi Bike Member E-Bike Fares at $3.65 and Freeze Prices Through
# 2029", nyc.gov/mayors-office): effective 2027-01-19 the member ebike cap
# drops to $3.65 for <=45-min rides (replacing the $5.40 Manhattan cap and
# the one-time 60 free ebike minutes); membership fee, member per-minute
# and overage rates frozen through 2029-05-26. NOT yet in effect - the
# constants above stay current until then.
ANNOUNCED_2027 = {"effective": "2027-01-19", "member_ebike_cap_usd": 3.65,
                  "freeze_through": "2029-05-26",
                  "source": "https://www.nyc.gov/mayors-office/news/2026/11/"
                            "mayor-mamdani-and-lyft-cap-citi-bike-member-e-bike-fares-at--3-6",
                  "announced": "2026-11-23"}

# Verified 2026-11-24 against FARE_SOURCE_URL.
FARES: dict[str, dict[str, Any]] = {
    "single_ride": {"label": "Single Ride", "unlock_usd": 4.99, "included_min": 30,
                    "classic_overage_per_min": 0.41, "ebike_per_min": 0.41},
    "day_pass": {"label": "Day Pass", "price_usd": 25.00, "included_min": 30,
                 "classic_overage_per_min": 0.41, "ebike_per_min": 0.41},
    "citibike_annual": {"label": "Citi Bike Annual", "annual_usd": 239.00, "monthly_usd": 19.92,
                        "included_min": 45, "classic_overage_per_min": 0.27,
                        "ebike_per_min": 0.27, "ebike_manhattan_cap_usd": 5.40,
                        "cap_note": "member ebike capped at $5.40 for rides <=45 min that "
                                    "enter or exit Manhattan (help.citibikenyc.com "
                                    "article 360039406631, verified 2026-11-25)"},
    "lyft_pink_all_access": {"label": "Lyft Pink All Access", "annual_usd": 199.00,
                             "included_min": 45, "ebike_per_min": 0.27,
                             "source": "https://www.lyft.com/memberships/lyft-pink-all-access-annual/faq",
                             "benefits_note": "Lyft FAQ 2026-11-24: unlimited free 45-min classic rides, "
                                              "free ebike unlocks, ebike minutes >=25% off, NYC included"},
    "reduced_fare": {"label": "Reduced Fare (NYCHA/SNAP)", "monthly_usd": 5.00},
}


def breakeven_rides_per_year(annual_fee: float, per_ride_cost: float) -> float:
    """Rides/year at which membership beats paying per ride (classic, <=30 min)."""
    if per_ride_cost <= 0:
        raise ValueError("per_ride_cost must be positive")
    return annual_fee / per_ride_cost


def member_cost_per_ride(annual_fee: float, rides_per_week: float, weeks: float = 52.0) -> float:
    """Effective membership cost per classic ride at a weekly ride rate."""
    if rides_per_week <= 0:
        raise ValueError("rides_per_week must be positive")
    return annual_fee / (rides_per_week * weeks)


# Catchment and denominator definitions for the availability metrics below:
# a neighborhood's catchment is the union of its curated NTA-2020 polygons
# (see geo.NEIGHBORHOOD_NTA_MAP); denominators are total docked capacity at
# all stations whose coordinates fall inside that catchment (active or
# not) at snapshot time. Bike availability = bikes_available / capacity; dock
# availability = docks_available / capacity. A single snapshot is a point
# observation, NOT a rider's success probability, so no cost inference is
# drawn from it (availability-vs-value inference removed 2026-11-24).


def value_report(
    neighborhood_availability: Mapping[str, Mapping[str, Any]],
    neighborhoods: Sequence[str],
    *,
    rides_per_week: float = 4.0,
) -> dict[str, Any]:
    """Fare math plus availability-adjusted value for chosen neighborhoods."""
    annual = float(FARES["citibike_annual"]["annual_usd"])
    pink = float(FARES["lyft_pink_all_access"]["annual_usd"])
    single = float(FARES["single_ride"]["unlock_usd"])
    per_ride = member_cost_per_ride(annual, rides_per_week)
    report: dict[str, Any] = {
        "fare_source": {"url": FARE_SOURCE_URL, "verified": FARE_VERIFIED_DATE},
        "assumptions": {
            "rides_per_week": rides_per_week,
            "breakeven_basis": "classic rides of at most 30 min: singles include 30 min "
            "then $0.41/min overage, so $239/$4.99 compares only trips both products cover",
        },
        "breakeven_rides_per_year_vs_single": round(breakeven_rides_per_year(annual, single), 1),
        "member_cost_per_ride": round(per_ride, 2),
        "single_ride_cost": single,
        "lyft_pink_all_access_annual": pink,
        "lyft_pink_undercuts_annual_by": round(annual - pink, 2),
        "neighborhoods": {},
    }
    for name in neighborhoods:
        row = neighborhood_availability.get(name)
        if not row:
            continue
        avail = float(row.get("bike_availability_pct", 0.0))
        dock = float(row.get("dock_open_pct", 0.0))
        report["neighborhoods"][name] = {
            "catchment": "curated NTA-2020 polygons (geo.NEIGHBORHOOD_NTA_MAP)",
            "denominator": "total capacity at stations in catchment (active or not), snapshot time",
            "bike_availability_pct_snapshot": avail,
            "dock_open_pct_snapshot": dock,
            "snapshot_not_a_probability": True,
            "ebike_share_of_available": round(
                row["ebikes_available"] / row["bikes_available"] * 100.0, 1
            ) if row["bikes_available"] else 0.0,
        }
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True,
                        help="Path to a citibike_value_analysis snapshot JSON (manual input).")
    parser.add_argument("--neighborhoods", default="Park Slope,East Village")
    parser.add_argument("--rides-per-week", type=float, default=4.0)
    args = parser.parse_args(argv)
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    agg = snapshot["data"]["neighborhood_availability"] if "data" in snapshot else snapshot["neighborhood_availability"]
    names = [n.strip() for n in args.neighborhoods.split(",") if n.strip() and n.strip() != OUTSIDE_KEY]
    report = value_report(agg, names, rides_per_week=args.rides_per_week)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
