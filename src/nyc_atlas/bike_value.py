"""Citi Bike usage/availability versus neighborhood price analysis.

Expands the atlas Bike Access layer: per-neighborhood live availability
(bikes, docks, e-bikes, empty/full stations) joined to benchmark asking
rents, with a Pearson correlation and an over/under-served ranking by
residual from the rent-availability regression line.

Live GBFS pulls are MANUAL ONLY (CLI entry point); pytest never calls the
network. Pure aggregation and statistics functions take feed dicts and an
optional injected polygon/code mapping for offline testing.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .fetch import PUBLIC_ENDPOINTS, fetch_json, write_dated_snapshot
from .geo import NEIGHBORHOOD_NTA_MAP, NtaPolygon, assign_point, load_nta_polygons

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURE_PATH = REPO_ROOT / "data" / "fixtures" / "nyc_neighborhoods_benchmark.json"
OUTSIDE_KEY = "OUTSIDE_ATLAS_NEIGHBORHOODS"


def default_code_to_neighborhood() -> dict[str, str]:
    return {code: name for name, codes in NEIGHBORHOOD_NTA_MAP.items() for code in codes}


def per_station_rows(
    station_info: Mapping[str, Any],
    station_status: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Join GBFS station_information to station_status into one row per station."""
    status_by_id = {
        str(s.get("station_id", "")): s
        for s in station_status.get("data", {}).get("stations", [])
    }
    rows: list[dict[str, Any]] = []
    for st in station_info.get("data", {}).get("stations", []):
        sid = str(st.get("station_id", ""))
        stat = status_by_id.get(sid, {})
        bikes = int(stat.get("num_bikes_available", 0))
        docks = int(stat.get("num_docks_available", 0))
        active = (
            int(stat.get("is_installed", 0)) == 1
            and int(stat.get("is_renting", 0)) == 1
            and int(stat.get("is_returning", 0)) == 1
        )
        rows.append(
            {
                "station_id": sid,
                "lon": float(st.get("lon", 0.0)),
                "lat": float(st.get("lat", 0.0)),
                "capacity": int(st.get("capacity", 0)),
                "active": active,
                "bikes_available": bikes,
                "ebikes_available": int(stat.get("num_ebikes_available", 0)),
                "docks_available": docks,
                "empty": active and bikes == 0,
                "full": active and docks == 0,
                "balanced": active and bikes > 0 and docks > 0,
            }
        )
    return rows


def aggregate_by_neighborhood(
    rows: Iterable[Mapping[str, Any]],
    *,
    polygons: Sequence[NtaPolygon] | None = None,
    code_to_neighborhood: Mapping[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Roll per-station rows up to atlas benchmark neighborhoods."""
    polys = list(polygons) if polygons is not None else load_nta_polygons()
    code_map = dict(code_to_neighborhood) if code_to_neighborhood else default_code_to_neighborhood()
    agg: dict[str, dict[str, Any]] = {
        name: {
            "stations": 0, "active_stations": 0, "capacity": 0,
            "bikes_available": 0, "ebikes_available": 0, "docks_available": 0,
            "empty_stations": 0, "full_stations": 0, "balanced_stations": 0,
        }
        for name in code_map.values()
    }
    for row in rows:
        code = assign_point(float(row["lon"]), float(row["lat"]), polys)
        name = code_map.get(code) if code else None
        if name is None:
            continue
        a = agg[name]
        a["stations"] += 1
        a["capacity"] += int(row["capacity"])
        if not row["active"]:
            continue
        a["active_stations"] += 1
        a["bikes_available"] += int(row["bikes_available"])
        a["ebikes_available"] += int(row["ebikes_available"])
        a["docks_available"] += int(row["docks_available"])
        a["empty_stations"] += 1 if row["empty"] else 0
        a["full_stations"] += 1 if row["full"] else 0
        a["balanced_stations"] += 1 if row["balanced"] else 0
    for name, a in agg.items():
        cap = a["capacity"]
        act = a["active_stations"]
        a["bike_availability_pct"] = round(a["bikes_available"] / cap * 100.0, 2) if cap else 0.0
        a["dock_open_pct"] = round(a["docks_available"] / cap * 100.0, 2) if cap else 0.0
        a["balanced_station_pct"] = round(a["balanced_stations"] / act * 100.0, 2) if act else 0.0
    return agg


def load_benchmark_rents(fixture_path: Path = DEFAULT_FIXTURE_PATH) -> dict[str, int]:
    """Median asking rent per neighborhood name from the benchmark fixture."""
    raw = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
    return {n["name"]: int(n["median_asking_rent_usd"]) for n in raw["neighborhoods"]}


def pearson(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pearson correlation; returns nan with fewer than 2 points or zero variance."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0.0 or vy == 0.0:
        return float("nan")
    return cov / math.sqrt(vx * vy)


def linregress(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float]:
    """Least-squares slope and intercept of y on x; (nan, nan) when degenerate."""
    n = len(xs)
    if n < 2:
        return float("nan"), float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    if vx == 0.0:
        return float("nan"), float("nan")
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx
    return slope, my - slope * mx


def availability_vs_rent(
    availability: Mapping[str, Mapping[str, Any]],
    rents: Mapping[str, int],
    *,
    metric: str = "bike_availability_pct",
) -> dict[str, Any]:
    """Correlate one availability metric with rent; rank residuals."""
    names = [n for n in rents if n in availability and availability[n]["capacity"] > 0]
    xs = [float(rents[n]) for n in names]
    ys = [float(availability[n][metric]) for n in names]
    r = pearson(xs, ys)
    slope, intercept = linregress(xs, ys)
    residuals = []
    if not math.isnan(slope):
        for n, x, y in zip(names, xs, ys):
            residuals.append(
                {"neighborhood": n, "rent_usd": int(x), metric: y,
                 "expected": round(slope * x + intercept, 2),
                 "residual": round(y - (slope * x + intercept), 2)}
            )
        residuals.sort(key=lambda d: d["residual"])
    return {
        "metric": metric,
        "n_neighborhoods": len(names),
        "pearson_r": round(r, 4) if not math.isnan(r) else None,
        "slope_per_1k_rent": round(slope * 1000.0, 3) if not math.isnan(slope) else None,
        "most_under_served": residuals[:5],
        "most_over_served": list(reversed(residuals[-5:])) if residuals else [],
    }


def fetch_live_analysis(output_dir: Path | str) -> dict[str, Any]:
    """MANUAL ONLY: pull live GBFS, aggregate per neighborhood, join rents."""
    info = fetch_json(PUBLIC_ENDPOINTS["citibike_station_info"].base_url)
    status = fetch_json(PUBLIC_ENDPOINTS["citibike_station_status"].base_url)
    rows = per_station_rows(info, status)
    agg = aggregate_by_neighborhood(rows)
    rents = load_benchmark_rents()
    result = {
        "gbfs_last_updated": status.get("last_updated"),
        "stations_total": len(rows),
        "neighborhood_availability": agg,
        "availability_vs_rent": {
            m: availability_vs_rent(agg, rents, metric=m)
            for m in ("bike_availability_pct", "balanced_station_pct")
        },
    }
    write_dated_snapshot(output_dir, result, prefix="citibike_value_analysis")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Pull live GBFS and write a dated snapshot.")
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "data" / "snapshots"))
    args = parser.parse_args(argv)
    if not args.live:
        parser.error("only --live is supported; tests exercise pure functions offline")
    result = fetch_live_analysis(args.output_dir)
    for metric, block in result["availability_vs_rent"].items():
        print(f"{metric}: r={block['pearson_r']} n={block['n_neighborhoods']} "
              f"slope/1k_rent={block['slope_per_1k_rent']}")
        for row in block["most_under_served"][:3]:
            print(f"  under-served: {row['neighborhood']} residual={row['residual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
