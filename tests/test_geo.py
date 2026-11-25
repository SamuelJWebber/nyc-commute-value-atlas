"""NTA-2020 polygon spatial join tests (pure stdlib ray-casting, committed subset fixture)."""

from __future__ import annotations

import pytest

from nyc_atlas.geo import (
    DEFAULT_NTA_SUBSET_PATH,
    NEIGHBORHOOD_NTA_MAP,
    NtaPolygon,
    _point_in_ring,
    _point_in_ringset,
    assign_point,
    count_points_by_nta,
    load_nta_polygons,
    neighborhood_nta_codes,
    summarize_points_by_neighborhood,
)

SQUARE = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]
HOLE = [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0], [3.0, 3.0]]


def test_ray_casting_square_membership() -> None:
    assert _point_in_ring(5.0, 5.0, SQUARE) is True
    assert _point_in_ring(15.0, 5.0, SQUARE) is False
    assert _point_in_ring(-1.0, -1.0, SQUARE) is False


def test_ringset_hole_exclusion() -> None:
    ringset = [SQUARE, HOLE]
    assert _point_in_ringset(1.0, 1.0, ringset) is True   # in square, outside hole
    assert _point_in_ringset(5.0, 5.0, ringset) is False  # inside the hole
    assert _point_in_ringset(20.0, 20.0, ringset) is False


def test_curated_map_covers_all_24_benchmark_neighborhoods() -> None:
    import json

    fixture = json.loads(
        (DEFAULT_NTA_SUBSET_PATH.parent / "nyc_neighborhoods_benchmark.json").read_text()
    )
    records = fixture["neighborhoods"] if isinstance(fixture, dict) else fixture
    names = {r["name"] for r in records}
    assert names == set(NEIGHBORHOOD_NTA_MAP), (
        f"map/fixture mismatch: {names ^ set(NEIGHBORHOOD_NTA_MAP)}"
    )


def test_subset_fixture_covers_every_mapped_nta() -> None:
    polys = load_nta_polygons()
    have = {p.nta2020 for p in polys}
    want = {code for codes in NEIGHBORHOOD_NTA_MAP.values() for code in codes}
    assert want <= have
    assert len(polys) == 36


def test_every_nta_polygon_contains_its_own_vertex_average() -> None:
    """Data-driven invariant: each subset NTA's largest-exterior-ring vertex
    average must resolve back to that NTA (verified true for all 36 at commit)."""
    polys = load_nta_polygons()
    for p in polys:
        ring = max((rs[0] for rs in p.polygons), key=len)
        cx = sum(c[0] for c in ring) / len(ring)
        cy = sum(c[1] for c in ring) / len(ring)
        assert assign_point(cx, cy, polys) == p.nta2020, p.nta2020


def test_assign_point_returns_none_outside_all_polygons() -> None:
    polys = load_nta_polygons()
    assert assign_point(-73.0, 40.0, polys) is None      # Atlantic Ocean
    assert assign_point(-74.30, 40.90, polys) is None    # west of the Hudson


def test_count_points_by_nta_conserves_totals() -> None:
    polys = load_nta_polygons()
    pts = []
    for p in polys[:5]:
        ring = max((rs[0] for rs in p.polygons), key=len)
        pts.append((sum(c[0] for c in ring) / len(ring), sum(c[1] for c in ring) / len(ring)))
    pts.append((-73.0, 40.0))  # unmatched
    counts = count_points_by_nta(pts, polys)
    assert counts["UNMATCHED"] == 1
    assert sum(counts.values()) == len(pts)


def test_summarize_points_by_neighborhood_rolls_up_multi_nta() -> None:
    """One point per mapped NTA must roll up to exactly the 24 neighborhoods."""
    polys = load_nta_polygons()
    pts = []
    for p in polys:
        ring = max((rs[0] for rs in p.polygons), key=len)
        pts.append((sum(c[0] for c in ring) / len(ring), sum(c[1] for c in ring) / len(ring)))
    summary = summarize_points_by_neighborhood(pts, polys)
    assert summary.get("OUTSIDE_ATLAS_NEIGHBORHOODS", 0) == 0
    assert sum(v for k, v in summary.items() if k != "OUTSIDE_ATLAS_NEIGHBORHOODS") == 36
    # Multi-NTA neighborhoods accumulate all their NTAs' points
    assert summary["Upper East Side"] == 3
    assert summary["Astoria"] == 3
    assert summary["Fordham"] == 2
    assert summary["East Village"] == 1


def test_neighborhood_nta_codes_unknown_raises() -> None:
    with pytest.raises(KeyError):
        neighborhood_nta_codes("Atlantis")
