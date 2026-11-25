"""Tests for static interactive HTML dashboard rendering, escaping, and freshness."""

from __future__ import annotations

import json
import re
from pathlib import Path

from nyc_atlas.render import build_dashboard, render_dashboard_html
from nyc_atlas.scoring import AtlasResult, NeighborhoodRecord, ScoreWeights, score_atlas, score_neighborhoods

REPO = Path(__file__).resolve().parents[1]
FIXTURE_PATH = REPO / "data" / "fixtures" / "nyc_neighborhoods_benchmark.json"
COMMITTED_HTML = REPO / "docs" / "index.html"


def test_rendered_dashboard_contains_required_interactive_controls_and_svg() -> None:
    atlas = score_atlas(FIXTURE_PATH)
    html_text = render_dashboard_html(atlas)

    assert "<!doctype html>" in html_text.lower()
    assert "Fixture-proven v0.1 benchmark snapshot" in html_text
    assert 'id="slider-transit"' in html_text
    assert 'id="slider-street"' in html_text
    assert 'id="slider-bike"' in html_text
    assert 'id="slider-max-rent"' in html_text
    assert 'id="borough-filters"' in html_text
    assert 'id="preset-buttons"' in html_text

    # Inline SVG scatter plot checks (scoped to the pre-rendered <svg> element)
    svg_match = re.search(r'<svg id="scatter-svg".*?</svg>', html_text, re.S)
    assert svg_match is not None
    svg_text = svg_match.group(0)
    assert 'class="ols-line"' in svg_text
    assert 'class="pareto-line"' in svg_text
    assert svg_text.count('class="point-node') == len(atlas.scored)
    assert svg_text.count('class="pareto-ring"') == len(atlas.pareto_frontier)

    # Sortable scorecard table checks
    assert 'id="scorecard-table"' in html_text
    tbody_match = re.search(r'<tbody id="scorecard-body">(.*?)</tbody>', html_text, re.S)
    assert tbody_match is not None
    tbody = tbody_match.group(1)
    assert tbody.count("<tr ") == len(atlas.scored)
    assert tbody.count("Best Value") == len(atlas.pareto_frontier)

    # Provenance & zero external CDN dependencies
    assert "s666-h6b7" in html_text
    assert "ereg-mcvp" in html_text
    assert "erm2-nwe9" in html_text
    assert "station_status.json" in html_text
    assert '<script src="http' not in html_text
    assert '<link rel="stylesheet" href="http' not in html_text

    # Embedded JSON payload parses cleanly
    json_match = re.search(
        r'<script id="atlas-data" type="application/json">(.*?)</script>', html_text, re.S
    )
    assert json_match is not None
    embedded = json.loads(json_match.group(1))
    assert len(embedded["records"]) == len(atlas.all_records)
    assert embedded["provenance_badge"] == "Fixture-proven v0.1 benchmark snapshot"


def test_html_escaping_prevents_script_and_markup_injection() -> None:
    malicious = [
        NeighborhoodRecord(
            id="evil-1",
            name='Test <script>alert("xss")</script> & Co',
            borough="Queens",
            subway_lines=("7", "<img onerror=alert(1)>"),
            midtown_commute_min=20,
            mta_wait_assessment_pct=84.0,
            mta_incidents_per_10k=4.0,
            nyc311_noise_per_1k=30.0,
            nyc311_heat_per_1k=20.0,
            nyc311_construction_per_1k=10.0,
            nyc311_per_1k_pop=60.0,
            citibike_dock_avail_pct=85.0,
            citibike_stations_per_sqkm=15.0,
            median_asking_rent_usd=2500.0,
            notes="</script><svg onload=alert(2)>",
        ),
        NeighborhoodRecord(
            id="safe-2",
            name="Safe Heights",
            borough="Brooklyn",
            subway_lines=("F",),
            midtown_commute_min=25,
            mta_wait_assessment_pct=80.0,
            mta_incidents_per_10k=5.5,
            nyc311_noise_per_1k=40.0,
            nyc311_heat_per_1k=25.0,
            nyc311_construction_per_1k=15.0,
            nyc311_per_1k_pop=80.0,
            citibike_dock_avail_pct=75.0,
            citibike_stations_per_sqkm=12.0,
            median_asking_rent_usd=3100.0,
            notes="Plain description.",
        ),
    ]
    scored, reg, bounds = score_neighborhoods(malicious, ScoreWeights())
    result = AtlasResult(
        provenance="test",
        provenance_badge='<b>Fixture</b>',
        snapshot_date="2026-11-22",
        description="test",
        sources=[],
        weights=ScoreWeights(),
        bounds=bounds,
        regression=reg,
        scored=scored,
        pareto_frontier=[s for s in scored if s.is_pareto],
        all_records=malicious,
    )
    html_text = render_dashboard_html(result)
    assert '<script>alert("xss")</script>' not in html_text
    assert "<svg onload=alert(2)>" not in html_text
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_text
    assert "<b>Fixture</b>" not in html_text


def test_committed_docs_index_html_matches_fresh_build(tmp_path: Path) -> None:
    assert COMMITTED_HTML.exists(), "docs/index.html must be generated and committed"
    fresh_path = build_dashboard(FIXTURE_PATH, tmp_path / "index.html")
    assert COMMITTED_HTML.read_text(encoding="utf-8") == fresh_path.read_text(encoding="utf-8")


def _tiny_bike_summary() -> dict:
    return {"cost": {
        "totals": {"rides": 100, "own_plan_fees_total_usd": 1234.5},
        "groups": {"member|classic_bike": {
            "rides": 100, "member_cost_mean": 0.1, "casual_cost_mean": 5.4,
            "own_plan_le_subway_share": 0.995}},
        "neighborhoods": {
            "East <Village>": {"rides": 100, "own_plan_fees_mean": 1.88,
                               "ebike_share": 0.65},
            "OUTSIDE_ATLAS_NEIGHBORHOODS": {"rides": 50}},
        "subway_comparison": {"base_fare_usd": 3.0, "verified": "2026-11-25"},
        "fare_verified": "2026-11-25"}}


def test_bike_october_section_renders_when_summary_provided() -> None:
    atlas = score_atlas(FIXTURE_PATH)
    html_text = render_dashboard_html(atlas, _tiny_bike_summary())
    assert "Citi Bike, October 2026" in html_text
    assert "marginal counterfactual pricing" in html_text
    assert "Member · classic" in html_text
    assert "99.5%" in html_text
    # injected neighborhood name is escaped, not raw
    assert "East &lt;Village&gt;" in html_text
    assert "East <Village>" not in html_text


def test_bike_october_section_omitted_without_summary() -> None:
    atlas = score_atlas(FIXTURE_PATH)
    html_text = render_dashboard_html(atlas)
    assert "Citi Bike, October 2026" not in html_text
