"""Per-ride counterfactual cost of observed Citi Bike trips under current fares.

Answers the "usage vs price" question directly from tripdata: what would
October's actual rides have cost under the published 2026 fare structure
(bike_fares.FARES, verified 2026-11-25 against citibikenyc.com/pricing and
help.citibikenyc.com articles)?

Fare rules encoded (all per-minute prices rounded UP to the nearest minute,
per Citi Bike help):
- annual member: 45 min classic included, $0.27/min classic overage;
  ebike $0.27/min, capped at $5.40 for rides <=45 min that enter or exit
  Manhattan (station coordinate in a Manhattan NTA-2020 polygon).
- casual (single ride): $4.99 base includes 30 min classic, $0.41/min
  beyond; ebike is "$0.41/minute ... regardless of your membership or pass
  type" (help article 360039406631) ON TOP of the $4.99 base - the day-pass
  help article calls the ebike fee an "upgrade", i.e. additive to the pass.

Not modeled (documented gaps): membership fixed fee amortisation (marginal
per-ride cost only); day-pass grouping (tripdata has no rider IDs); NJ
rates ($0.23/$0.41 per min) - rides are costed at NYC rates, Jersey City /
Hoboken rides are a small share and the difference is per-minute only;
member "classic mode" free ebike rentals (not detectable in tripdata);
the announced 2027-01-19 cap change (bike_fares.ANNOUNCED_2027, not yet
in effect).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

from .bike_fares import ANNOUNCED_2027, FARES, FARE_SOURCE_URL, FARE_VERIFIED_DATE
from .geo import REPO_ROOT, load_nta_polygons

FULL_NTA_PATH = REPO_ROOT / "data" / "fixtures" / "nta2020_full.geojson"

MEMBER_INCLUDED_MIN = FARES["citibike_annual"]["included_min"]            # 45
MEMBER_OVERAGE = FARES["citibike_annual"]["classic_overage_per_min"]      # 0.27
MEMBER_EBIKE = FARES["citibike_annual"]["ebike_per_min"]                  # 0.27
MEMBER_EBIKE_CAP = FARES["citibike_annual"]["ebike_manhattan_cap_usd"]    # 5.40
CASUAL_BASE = FARES["single_ride"]["unlock_usd"]                          # 4.99
CASUAL_INCLUDED_MIN = FARES["single_ride"]["included_min"]                # 30
CASUAL_OVERAGE = FARES["single_ride"]["classic_overage_per_min"]          # 0.41
CASUAL_EBIKE = FARES["single_ride"]["ebike_per_min"]                      # 0.41

COST_BUCKETS = ("0", "0-2", "2-5", "5-10", "10+")

# Subway alternative for the value comparison: MTA base fare verified
# 2026-11-25 against https://www.mta.info/fares-tolls/subway-bus ("The fare
# is $3 for most riders on subways and local ... buses"; OMNY weekly cap
# $35). Comparison is MARGINAL per-ride fee vs one subway fare - it ignores
# transfers, trip length, and the subway weekly cap.
SUBWAY_BASE_FARE_USD = 3.00
SUBWAY_FARE_SOURCE = "https://www.mta.info/fares-tolls/subway-bus"
SUBWAY_FARE_VERIFIED = "2026-11-25"


def ceil_minutes(minutes: float) -> int:
    """Billable minutes: Citi Bike rounds per-minute prices UP to whole minutes."""
    return max(0, math.ceil(minutes - 1e-9))


def member_cost(minutes: float, rideable_type: str, touches_manhattan: bool) -> float:
    """Marginal per-ride fee for an annual member (fixed fee not amortised)."""
    m = ceil_minutes(minutes)
    if rideable_type == "electric_bike":
        cost = MEMBER_EBIKE * m
        if m <= MEMBER_INCLUDED_MIN and touches_manhattan:
            cost = min(cost, MEMBER_EBIKE_CAP)
        return round(cost, 2)
    return round(MEMBER_OVERAGE * max(0, m - MEMBER_INCLUDED_MIN), 2)


def casual_cost(minutes: float, rideable_type: str) -> float:
    """Single-ride price for a non-member ride."""
    m = ceil_minutes(minutes)
    if rideable_type == "electric_bike":
        return round(CASUAL_BASE + CASUAL_EBIKE * m, 2)
    return round(CASUAL_BASE + CASUAL_OVERAGE * max(0, m - CASUAL_INCLUDED_MIN), 2)


def ride_cost(minutes: float, rideable_type: str, is_member: bool,
              touches_manhattan: bool) -> float:
    if is_member:
        return member_cost(minutes, rideable_type, touches_manhattan)
    return casual_cost(minutes, rideable_type)


def _bucket(cost: float) -> str:
    if cost == 0:
        return "0"
    if cost < 2:
        return "0-2"
    if cost < 5:
        return "2-5"
    if cost < 10:
        return "5-10"
    return "10+"


def _parse_minutes(started: str, ended: str) -> float | None:
    try:
        t0 = datetime.strptime(started[:19], "%Y-%m-%d %H:%M:%S")
        t1 = datetime.strptime(ended[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    minutes = (t1 - t0).total_seconds() / 60.0
    return minutes if 0 <= minutes < 24 * 60 else None


def cost_trip_rows(rows: Iterable[Mapping[str, str]],
                   borough_of, seen_ride_ids: set | None = None,
                   neighborhood_of=None) -> dict[str, Any]:
    """Stream-aggregate counterfactual ride costs.

    borough_of(lng, lat) -> borough name or None; results are cached per
    station coordinate by the caller's closure. seen_ride_ids, when
    provided, deduplicates across rows and file parts (same contract as
    bike_trips.aggregate_trip_rows), keeping ride counts consistent with
    the flow/aggregate results.
    """
    groups: dict[str, dict[str, Any]] = {}
    hoods: dict[str, dict[str, Any]] = {}
    total = 0
    skipped = 0
    duplicates = 0
    manhattan_rides = 0
    capped_rides = 0
    own_plan_total = 0.0
    for row in rows:
        ride_id = (row.get("ride_id") or "").strip()
        if seen_ride_ids is not None and ride_id:
            if ride_id in seen_ride_ids:
                duplicates += 1
                continue
            seen_ride_ids.add(ride_id)
        minutes = _parse_minutes((row.get("started_at") or "").strip(),
                                 (row.get("ended_at") or "").strip())
        if minutes is None:
            skipped += 1
            continue
        total += 1
        rt = (row.get("member_casual") or "unknown").strip()
        bt = (row.get("rideable_type") or "unknown").strip()
        is_member = rt == "member"
        try:
            s_lng, s_lat = float(row["start_lng"]), float(row["start_lat"])
            e_lng, e_lat = float(row["end_lng"]), float(row["end_lat"])
        except (KeyError, ValueError):
            s_lng = s_lat = e_lng = e_lat = float("nan")
        touches_manhattan = (
            borough_of(s_lng, s_lat) == "Manhattan"
            or borough_of(e_lng, e_lat) == "Manhattan")
        if touches_manhattan:
            manhattan_rides += 1
        mcost = member_cost(minutes, bt, touches_manhattan)
        ccost = casual_cost(minutes, bt)
        if (is_member and bt == "electric_bike" and touches_manhattan
                and ceil_minutes(minutes) <= MEMBER_INCLUDED_MIN
                and MEMBER_EBIKE * ceil_minutes(minutes) > MEMBER_EBIKE_CAP):
            capped_rides += 1
        own_plan_total += mcost if is_member else ccost
        g = groups.setdefault(f"{rt}|{bt}", {
            "rides": 0, "total_minutes": 0.0,
            "member_cost_total": 0.0, "casual_cost_total": 0.0,
            "own_plan_le_subway": 0,
            "member_cost_buckets": Counter(), "casual_cost_buckets": Counter()})
        g["rides"] += 1
        g["total_minutes"] += minutes
        g["member_cost_total"] += mcost
        g["casual_cost_total"] += ccost
        g["member_cost_buckets"][_bucket(mcost)] += 1
        g["casual_cost_buckets"][_bucket(ccost)] += 1
        g["own_plan_le_subway"] += (mcost if is_member else ccost) <= SUBWAY_BASE_FARE_USD
        if neighborhood_of is not None:
            hname = neighborhood_of(s_lng, s_lat)
            h = hoods.setdefault(hname, {
                "rides": 0, "own_plan_fees_total": 0.0,
                "member_cost_total": 0.0, "casual_cost_total": 0.0,
                "ebike_rides": 0, "casual_rides": 0, "own_plan_le_subway": 0})
            h["rides"] += 1
            h["own_plan_fees_total"] += mcost if is_member else ccost
            h["member_cost_total"] += mcost
            h["casual_cost_total"] += ccost
            h["ebike_rides"] += bt == "electric_bike"
            h["casual_rides"] += not is_member
            h["own_plan_le_subway"] += (mcost if is_member else ccost) <= SUBWAY_BASE_FARE_USD
    for h in hoods.values():
        if h["rides"]:
            h["own_plan_fees_mean"] = round(h["own_plan_fees_total"] / h["rides"], 4)
            h["member_cost_mean"] = round(h["member_cost_total"] / h["rides"], 4)
            h["casual_cost_mean"] = round(h["casual_cost_total"] / h["rides"], 4)
            h["ebike_share"] = round(h["ebike_rides"] / h["rides"], 4)
            h["casual_share"] = round(h["casual_rides"] / h["rides"], 4)
            h["own_plan_le_subway_share"] = round(h["own_plan_le_subway"] / h["rides"], 4)
        h["own_plan_fees_total"] = round(h["own_plan_fees_total"], 2)
        h["member_cost_total"] = round(h["member_cost_total"], 2)
        h["casual_cost_total"] = round(h["casual_cost_total"], 2)
    for g in groups.values():
        if g["rides"]:
            g["member_cost_mean"] = round(g["member_cost_total"] / g["rides"], 4)
            g["casual_cost_mean"] = round(g["casual_cost_total"] / g["rides"], 4)
            g["own_plan_le_subway_share"] = round(g["own_plan_le_subway"] / g["rides"], 4)
        g["total_minutes"] = round(g["total_minutes"], 1)
        g["member_cost_total"] = round(g["member_cost_total"], 2)
        g["casual_cost_total"] = round(g["casual_cost_total"], 2)
        g["member_cost_buckets"] = dict(g["member_cost_buckets"])
        g["casual_cost_buckets"] = dict(g["casual_cost_buckets"])
    result = {"rides": total, "skipped": skipped, "duplicates": duplicates,
              "manhattan_touching_rides": manhattan_rides,
              "member_ebike_cap_applied_rides": capped_rides,
              "own_plan_fees_total_usd": round(own_plan_total, 2),
              "groups": groups}
    if neighborhood_of is not None:
        result["neighborhoods"] = hoods
    return result


def run_month_cost(zip_path: Path, output_dir: Path | str = Path("results")
                   ) -> dict[str, Any]:
    """MANUAL ONLY: counterfactual ride costs for every CSV part of a monthly zip."""
    polygons = load_nta_polygons(FULL_NTA_PATH)  # full NTA-2020, all boroughs
    subset_polygons = load_nta_polygons()  # curated atlas subset
    from .geo import NEIGHBORHOOD_NTA_MAP, assign_point
    code_to_hood = {code: name for name, codes in NEIGHBORHOOD_NTA_MAP.items()
                    for code in codes}
    cache: dict[tuple[float, float], str | None] = {}
    hood_cache: dict[tuple[float, float], str] = {}

    def neighborhood_of(lng: float, lat: float) -> str:
        if math.isnan(lng) or math.isnan(lat):
            return "UNKNOWN"
        key = (round(lng, 5), round(lat, 5))
        if key not in hood_cache:
            code = assign_point(key[0], key[1], subset_polygons)
            hood_cache[key] = code_to_hood.get(code, "OUTSIDE_ATLAS_NEIGHBORHOODS")
        return hood_cache[key]

    def borough_of(lng: float, lat: float) -> str | None:
        if math.isnan(lng) or math.isnan(lat):
            return None
        key = (round(lng, 5), round(lat, 5))
        if key not in cache:
            hit = None
            for p in polygons:
                if p.contains(key[0], key[1]):
                    hit = p.boroname
                    break
            cache[key] = hit
        return cache[key]

    parts: dict[str, dict[str, Any]] = {}
    merged: dict[str, dict[str, Any]] = {}
    merged_hoods: dict[str, dict[str, Any]] = {}
    seen: set = set()
    totals = {"rides": 0, "skipped": 0, "duplicates": 0,
              "manhattan_touching_rides": 0,
              "member_ebike_cap_applied_rides": 0, "own_plan_fees_total_usd": 0.0}
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.endswith(".csv"):
                continue
            with zf.open(name) as fh:
                text = io.TextIOWrapper(fh, encoding="utf-8", errors="replace")
                part = cost_trip_rows(csv.DictReader(text), borough_of, seen,
                                      neighborhood_of)
            parts[name] = {"rides": part["rides"], "skipped": part["skipped"],
                           "duplicates": part["duplicates"]}
            for k in totals:
                totals[k] += part[k]
            for gname, g in part["groups"].items():
                m = merged.setdefault(gname, {
                    "rides": 0, "total_minutes": 0.0,
                    "member_cost_total": 0.0, "casual_cost_total": 0.0,
                    "own_plan_le_subway": 0,
                    "member_cost_buckets": Counter(), "casual_cost_buckets": Counter()})
                m["rides"] += g["rides"]
                m["total_minutes"] += g["total_minutes"]
                m["member_cost_total"] += g["member_cost_total"]
                m["casual_cost_total"] += g["casual_cost_total"]
                m["own_plan_le_subway"] += g["own_plan_le_subway"]
                m["member_cost_buckets"].update(g["member_cost_buckets"])
                m["casual_cost_buckets"].update(g["casual_cost_buckets"])
            for hname, h in part.get("neighborhoods", {}).items():
                mh = merged_hoods.setdefault(hname, {
                    "rides": 0, "own_plan_fees_total": 0.0,
                    "member_cost_total": 0.0, "casual_cost_total": 0.0,
                    "ebike_rides": 0, "casual_rides": 0, "own_plan_le_subway": 0})
                for k in mh:
                    mh[k] += h[k]
    for h in merged_hoods.values():
        if h["rides"]:
            h["own_plan_fees_mean"] = round(h["own_plan_fees_total"] / h["rides"], 4)
            h["member_cost_mean"] = round(h["member_cost_total"] / h["rides"], 4)
            h["casual_cost_mean"] = round(h["casual_cost_total"] / h["rides"], 4)
            h["ebike_share"] = round(h["ebike_rides"] / h["rides"], 4)
            h["casual_share"] = round(h["casual_rides"] / h["rides"], 4)
            h["own_plan_le_subway_share"] = round(h["own_plan_le_subway"] / h["rides"], 4)
        h["own_plan_fees_total"] = round(h["own_plan_fees_total"], 2)
        h["member_cost_total"] = round(h["member_cost_total"], 2)
        h["casual_cost_total"] = round(h["casual_cost_total"], 2)
    for g in merged.values():
        if g["rides"]:
            g["member_cost_mean"] = round(g["member_cost_total"] / g["rides"], 4)
            g["casual_cost_mean"] = round(g["casual_cost_total"] / g["rides"], 4)
            g["own_plan_le_subway_share"] = round(g["own_plan_le_subway"] / g["rides"], 4)
        g["total_minutes"] = round(g["total_minutes"], 1)
        g["member_cost_total"] = round(g["member_cost_total"], 2)
        g["casual_cost_total"] = round(g["casual_cost_total"], 2)
        g["member_cost_buckets"] = dict(g["member_cost_buckets"])
        g["casual_cost_buckets"] = dict(g["casual_cost_buckets"])
    result = {
        "source_zip": str(zip_path),
        "basis": "counterfactual per-ride cost of every observed ride under "
                 "the published 2026 Citi Bike fare structure; member rides "
                 "at annual-member rates, casual rides at single-ride rates, "
                 "and both alternatives shown per group. Per-minute prices "
                 "rounded up to whole minutes; member ebike capped at $5.40 "
                 "for <=45-min rides touching Manhattan (NTA-2020 polygons). "
                 "Marginal fees only - membership fixed fee not amortised; "
                 "NJ per-minute difference not modeled; see module docstring.",
        "fare_source": FARE_SOURCE_URL,
        "fare_verified": FARE_VERIFIED_DATE,
        "announced_2027_change": ANNOUNCED_2027,
        "file_parts": parts,
        "totals": {k: (round(v, 2) if isinstance(v, float) else v)
                   for k, v in totals.items()},
        "groups": merged,
        "neighborhoods": dict(sorted(merged_hoods.items(),
                                     key=lambda kv: -kv[1]["rides"])),
        "subway_comparison": {"base_fare_usd": SUBWAY_BASE_FARE_USD,
                              "source": SUBWAY_FARE_SOURCE,
                              "verified": SUBWAY_FARE_VERIFIED,
                              "note": "own_plan_le_subway_share = share of rides whose "
                                      "marginal own-plan fee is <= one subway base fare; "
                                      "marginal fees only, ignores transfers, trip "
                                      "length and the OMNY weekly cap"},
        "neighborhood_basis": "start-station coordinate assigned to the curated "
                              "atlas NTA-2020 subset (36 NTAs); rides outside "
                              "those polygons under OUTSIDE_ATLAS_NEIGHBORHOODS",
    }
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    month = Path(zip_path).stem.replace("tripdata-", "").replace("tripdata_", "")
    out_path = out_dir / f"tripdata_{month}_cost.json"
    out_path.write_text(json.dumps(result, indent=2))
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip_path", type=Path)
    parser.add_argument("--output-dir", default="results")
    args = parser.parse_args(argv)
    result = run_month_cost(args.zip_path, args.output_dir)
    for gname, g in sorted(result["groups"].items()):
        print(f"{gname}: {g['rides']} rides, member mean "
              f"${g.get('member_cost_mean')}, casual mean ${g.get('casual_cost_mean')}")
    print(f"total rides {result['totals']['rides']}, own-plan fees "
          f"${result['totals']['own_plan_fees_total_usd']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
