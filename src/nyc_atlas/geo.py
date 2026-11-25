"""Pure-stdlib NTA-2020 polygon spatial join for neighborhood-level rollups.

Maps arbitrary (lon, lat) points - Citi Bike stations, 311 complaint locations,
subway stops - onto NYC Neighborhood Tabulation Area (NTA-2020) polygons with
ray-casting point-in-polygon, so live `fetch.py` snapshots can aggregate into the
atlas's 24-neighborhood benchmark rows without any third-party GIS dependency.

The committed subset fixture (`data/fixtures/nta2020_atlas_subset.geojson`) is
derived from the public NYC NTA-2020 boundary release (NYC Open Data resource
`9nt8-h7nd`, 262 features) reduced to the NTAs covered by the atlas benchmark,
coordinates rounded to 6 decimal places. Fixture-proven; live boundary changes
after the 2020 release are not tracked.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_NTA_SUBSET_PATH = REPO_ROOT / "data" / "fixtures" / "nta2020_atlas_subset.geojson"

# Curated map: each atlas benchmark neighborhood -> its NTA-2020 codes (one or more).
# Multi-NTA neighborhoods follow the NTA-2020 split (e.g. Upper East Side covers
# Lenox Hill, Carnegie Hill, and Yorkville NTAs).
NEIGHBORHOOD_NTA_MAP: dict[str, tuple[str, ...]] = {
    "Chelsea": ("MN0401",),
    "Upper West Side": ("MN0701", "MN0702", "MN0703"),
    "Upper East Side": ("MN0801", "MN0802", "MN0803"),
    "East Village": ("MN0303",),
    "Central Harlem": ("MN1001", "MN1002"),
    "Washington Heights": ("MN1201", "MN1202"),
    "Park Slope": ("BK0602",),
    "Williamsburg": ("BK0102",),
    "Fort Greene": ("BK0203",),
    "Crown Heights": ("BK0802", "BK0901"),
    "Bushwick": ("BK0401", "BK0402"),
    "Sunset Park": ("BK0702", "BK0703"),
    "Bay Ridge": ("BK1001",),
    "Long Island City": ("QN0201",),
    "Astoria": ("QN0101", "QN0102", "QN0103"),
    "Sunnyside": ("QN0202",),
    "Jackson Heights": ("QN0301",),
    "Forest Hills": ("QN0602",),
    "Ridgewood": ("QN0502",),
    "Mott Haven": ("BX0101",),
    "Concourse": ("BX0401",),
    "Riverdale": ("BX0803",),
    "Pelham Bay": ("BX1003",),
    "Fordham": ("BX0701", "BX0503"),
}


class NtaPolygon:
    """One NTA-2020 feature: code, name, borough, and its polygon rings."""

    __slots__ = ("nta2020", "ntaname", "boroname", "polygons")

    def __init__(self, nta2020: str, ntaname: str, boroname: str, polygons: list) -> None:
        self.nta2020 = nta2020
        self.ntaname = ntaname
        self.boroname = boroname
        # polygons: list of ringsets; each ringset is [exterior, hole1, ...],
        # each ring a list of [lon, lat] pairs.
        self.polygons = polygons

    def contains(self, lon: float, lat: float) -> bool:
        return any(_point_in_ringset(lon, lat, ringset) for ringset in self.polygons)


def _point_in_ring(lon: float, lat: float, ring: Sequence[Sequence[float]]) -> bool:
    """Ray-casting point-in-polygon on one closed ring."""
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat):
            x_cross = (xj - xi) * (lat - yi) / (yj - yi) + xi
            if lon < x_cross:
                inside = not inside
        j = i
    return inside


def _point_in_ringset(lon: float, lat: float, ringset: Sequence) -> bool:
    """Point is inside a ringset when inside its exterior and outside every hole."""
    if not ringset:
        return False
    if not _point_in_ring(lon, lat, ringset[0]):
        return False
    return not any(_point_in_ring(lon, lat, hole) for hole in ringset[1:])


def load_nta_polygons(path: Path = DEFAULT_NTA_SUBSET_PATH) -> list[NtaPolygon]:
    """Load NTA polygons from a GeoJSON FeatureCollection (Polygon or MultiPolygon)."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("type") != "FeatureCollection":
        raise ValueError(f"{path}: expected a GeoJSON FeatureCollection")
    polygons: list[NtaPolygon] = []
    for feature in payload.get("features", []):
        props = feature.get("properties", {})
        geom = feature.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Polygon":
            polys = [coords]
        elif gtype == "MultiPolygon":
            polys = coords
        else:
            raise ValueError(f"{path}: unsupported geometry type {gtype!r}")
        polygons.append(
            NtaPolygon(
                nta2020=str(props["nta2020"]),
                ntaname=str(props["ntaname"]),
                boroname=str(props["boroname"]),
                polygons=polys,
            )
        )
    return polygons


def assign_point(lon: float, lat: float, polygons: Iterable[NtaPolygon]) -> str | None:
    """Return the NTA-2020 code containing the point, or None when outside all."""
    for poly in polygons:
        if poly.contains(lon, lat):
            return poly.nta2020
    return None


def count_points_by_nta(
    points: Iterable[tuple[float, float]], polygons: Iterable[NtaPolygon]
) -> dict[str, int]:
    """Count (lon, lat) points per NTA code; unmatched points land under 'UNMATCHED'."""
    polys = list(polygons)
    counts: dict[str, int] = {p.nta2020: 0 for p in polys}
    for lon, lat in points:
        code = assign_point(lon, lat, polys)
        counts[code if code is not None else "UNMATCHED"] = counts.get(
            code if code is not None else "UNMATCHED", 0
        ) + 1
    return counts


def neighborhood_nta_codes(neighborhood: str) -> tuple[str, ...]:
    """Curated NTA codes for an atlas benchmark neighborhood; KeyError when unmapped."""
    return NEIGHBORHOOD_NTA_MAP[neighborhood]


def summarize_points_by_neighborhood(
    points: Iterable[tuple[float, float]],
    polygons: Iterable[NtaPolygon] | None = None,
) -> dict[str, int]:
    """Roll (lon, lat) points up to atlas benchmark neighborhood names."""
    polys = list(polygons) if polygons is not None else load_nta_polygons()
    code_to_neighborhood = {
        code: name for name, codes in NEIGHBORHOOD_NTA_MAP.items() for code in codes
    }
    summary: dict[str, int] = {name: 0 for name in NEIGHBORHOOD_NTA_MAP}
    for lon, lat in points:
        code = assign_point(lon, lat, polys)
        name = code_to_neighborhood.get(code) if code else None
        key = name if name is not None else "OUTSIDE_ATLAS_NEIGHBORHOODS"
        summary[key] = summary.get(key, 0) + 1
    return summary
