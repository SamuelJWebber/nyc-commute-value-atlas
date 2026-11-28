"""Tests for static interactive HTML dashboard rendering, escaping, and freshness."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from nyc_atlas.render import build_dashboard, render_dashboard_html
from nyc_atlas.scoring import (
    WORK_HUBS,
    AtlasResult,
    NeighborhoodRecord,
    ScoreWeights,
    score_atlas,
    score_neighborhoods,
)

REPO = Path(__file__).resolve().parents[1]
FIXTURE_PATH = REPO / "data" / "fixtures" / "nyc_neighborhoods_benchmark.json"
COMMITTED_HTML = REPO / "docs" / "index.html"


def test_rendered_dashboard_contains_required_interactive_controls_and_svg() -> None:
    atlas = score_atlas(FIXTURE_PATH)
    html_text = render_dashboard_html(atlas)

    assert "<!doctype html>" in html_text.lower()
    assert "Fixture-proven v0.2 benchmark snapshot" in html_text
    assert 'id="select-hub"' in html_text
    for hub_id in WORK_HUBS:
        assert f'value="{hub_id}"' in html_text
    assert 'id="slider-transit"' in html_text
    assert 'id="slider-street"' in html_text
    assert 'id="slider-bike"' in html_text
    assert 'id="slider-commute"' in html_text
    assert 'id="slider-max-rent"' in html_text
    assert 'id="slider-max-commute"' in html_text
    assert 'id="borough-filters"' in html_text
    assert 'id="preset-buttons"' in html_text
    assert 'id="download-csv"' in html_text

    # Inline SVG scatter plot checks (scoped to the pre-rendered <svg> element)
    svg_match = re.search(r'<svg id="scatter-svg".*?</svg>', html_text, re.S)
    assert svg_match is not None
    svg_text = svg_match.group(0)
    assert 'class="ols-line"' in svg_text
    assert 'class="pareto-line"' in svg_text
    assert svg_text.count('class="point-node') == len(atlas.scored)
    assert svg_text.count('class="pareto-ring"') == len(atlas.pareto_frontier)

    # Sortable 12-column scorecard table checks
    assert 'id="scorecard-table"' in html_text
    thead_match = re.search(r'<table class="scorecard" id="scorecard-table">\s*<thead>(.*?)</thead>', html_text, re.S)
    assert thead_match is not None
    assert thead_match.group(1).count("<th ") == 12
    assert 'data-sort="commute_score"' in thead_match.group(1)
    assert 'data-sort="effective_commute_min"' in thead_match.group(1)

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
    assert embedded["provenance_badge"] == "Fixture-proven v0.2 benchmark snapshot"
    assert [h["id"] for h in embedded["work_hubs"]] == list(WORK_HUBS)
    assert embedded["constants"]["transfer_penalty_min"] == 5.0
    assert embedded["defaults"]["commute"] == 25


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


@pytest.mark.parametrize(("rent", "minutes"), [(3000, 30), (2999.99, 29.75), (1000, 90)])
def test_filtered_build_preserves_caps_on_first_render(tmp_path, rent, minutes):
    hub = "fidi_fulton"
    page = build_dashboard(FIXTURE_PATH, tmp_path / "index.html", hub=hub,
                           max_rent_usd=rent, max_commute_min=minutes).read_text()
    data = json.loads(re.search(r'<script id="atlas-data"[^>]*>(.*?)</script>', page).group(1))
    assert data["defaults"]["max_rent"] == rent
    assert data["defaults"]["max_commute"] == minutes
    for field, cap in (("rent", rent), ("commute", minutes)):
        tag = re.search(fr'<input id="slider-max-{field}"[^>]+>', page).group()
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        assert float(attrs["value"]) == cap
        assert float(attrs["min"]) <= cap <= float(attrs["max"])
        assert attrs["step"] == "any" or (cap - float(attrs["min"])) % float(attrs["step"]) == 0

    initial = score_atlas(FIXTURE_PATH, hub=hub, max_rent_usd=rent, max_commute_min=minutes)
    rows = re.search(r'<tbody id="scorecard-body">(.*?)</tbody>', page, re.S).group(1)
    assert rows.count("data-id=") == len(initial.scored)


def test_client_js_scoring_parity_and_csv_export_via_node() -> None:
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("Node.js runtime not installed; skipping client JS parity test.")

    html_text = COMMITTED_HTML.read_text(encoding="utf-8")
    json_match = re.search(
        r'<script id="atlas-data" type="application/json">(.*?)</script>', html_text, re.S
    )
    script_match = re.search(
        r'<script id="atlas-data"[^>]*>.*?</script>\s*<script>(.*?)</script>',
        html_text,
        re.S,
    )
    assert json_match is not None
    assert script_match is not None

    atlas = score_atlas(FIXTURE_PATH)
    scenarios = [
        {
            "label": "midtown_default",
            "hub": "midtown_grand_central",
            "weights": [30, 25, 20, 25],
            "maxRent": None,
            "maxCommute": None,
            "boroughs": ["ALL"],
        },
        {
            "label": "hudson_yards_filtered",
            "hub": "hudson_yards_penn",
            "weights": [45, 15, 10, 30],
            "maxRent": 3800.0,
            "maxCommute": 35.0,
            "boroughs": ["Manhattan", "Queens"],
        },
        {
            "label": "fidi_fulton_fast_commute",
            "hub": "fidi_fulton",
            "weights": [20, 15, 10, 55],
            "maxRent": None,
            "maxCommute": 40.0,
            "boroughs": ["ALL"],
        },
        {
            "label": "downtown_bk_zero_fallback",
            "hub": "downtown_brooklyn",
            "weights": [0, 0, 0, 0],
            "maxRent": 4200.0,
            "maxCommute": 45.0,
            "boroughs": ["Brooklyn", "Manhattan", "Queens"],
        },
    ]

    node_driver = """
const vm = require("vm");
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const makeEl = () => ({
  style: {},
  value: "",
  textContent: "",
  innerHTML: "",
  classList: { toggle() {}, add() {}, remove() {} },
  addEventListener() {},
  querySelectorAll: () => [],
  getAttribute: () => null,
  closest: () => null,
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 460 }),
});
const els = new Map();
const sandbox = {
  document: {
    documentElement: { getAttribute: () => null, setAttribute() {} },
    getElementById(id) {
      if (id === "atlas-data") return { textContent: input.dataJson };
      if (!els.has(id)) els.set(id, makeEl());
      return els.get(id);
    },
    querySelectorAll: () => [],
  },
  window: { matchMedia: () => ({ matches: false }) },
  Math, Number, String, Boolean, Array, Object, Set, Map, JSON, Date,
  setTimeout, clearTimeout,
  globalThis: null,
};
sandbox.globalThis = sandbox;
vm.runInNewContext(input.scriptSrc, sandbox);
const eng = sandbox.__NYC_ATLAS_ENGINE__;
const results = input.scenarios.map((sc) => {
  const out = eng.computeAtlas(eng.DATA.records, eng.DATA.bounds, eng.DATA.constants, {
    hub: sc.hub,
    wTransit: sc.weights[0],
    wStreet: sc.weights[1],
    wBike: sc.weights[2],
    wCommute: sc.weights[3],
    maxRent: sc.maxRent,
    maxCommute: sc.maxCommute,
    boroughs: sc.boroughs,
  });
  return { label: sc.label, out };
});
const csvStandard = eng.buildCsv(results[0].out.items.slice(0, 3), "midtown_grand_central", "Midtown / Grand Central");
const csvSpecial = eng.buildCsv([
  {
    ...results[0].out.items[0],
    record: {
      ...results[0].out.items[0].record,
      name: 'SoHo, "North"',
      subway_lines: ["A", "C", "E"],
    },
  },
], "midtown_grand_central", "Midtown / Grand Central");
process.stdout.write(JSON.stringify({ results, csvStandard, csvSpecial }));
"""
    payload_in = json.dumps(
        {
            "dataJson": json_match.group(1),
            "scriptSrc": script_match.group(1),
            "scenarios": scenarios,
        }
    )
    proc = subprocess.run(
        [node_bin, "-e", node_driver],
        input=payload_in,
        text=True,
        capture_output=True,
        check=True,
    )
    js_payload = json.loads(proc.stdout)

    for sc, js_res in zip(scenarios, js_payload["results"]):
        raw_w = sc["weights"]
        py_w = ScoreWeights(1, 1, 1, 1) if sum(raw_w) <= 0 else ScoreWeights(*raw_w)
        py_boroughs = None if sc["boroughs"] == ["ALL"] else sc["boroughs"]
        py_scored, py_reg, _ = score_neighborhoods(
            atlas.all_records,
            py_w,
            hub=sc["hub"],
            max_rent_usd=sc["maxRent"],
            max_commute_min=sc["maxCommute"],
            boroughs=py_boroughs,
        )
        js_out = js_res["out"]
        js_reg = js_out["reg"]
        js_items = js_out["items"]

        assert js_reg["n"] == py_reg.n
        assert math.isclose(js_reg["intercept"], py_reg.intercept, abs_tol=1e-9)
        assert math.isclose(js_reg["slope"], py_reg.slope, abs_tol=1e-9)
        assert math.isclose(js_reg["r_squared"], py_reg.r_squared, abs_tol=1e-9)
        assert math.isclose(js_reg["rmse"], py_reg.rmse, abs_tol=1e-9)
        assert len(js_items) == len(py_scored)

        for py_item, js_item in zip(py_scored, js_items):
            assert js_item["record"]["id"] == py_item.record.id
            assert js_item["rank"] == py_item.rank
            assert js_item["value_rank"] == py_item.value_rank
            assert js_item["is_pareto"] is py_item.is_pareto
            assert js_item["commute_minutes"] == py_item.commute_minutes
            assert js_item["commute_transfers"] == py_item.commute_transfers
            for field in (
                "transit_score",
                "street_score",
                "bike_score",
                "commute_score",
                "effective_commute_min",
                "rent_index",
                "composite_score",
                "expected_rent_usd",
                "rent_residual_usd",
                "value_surplus_usd",
                "value_surplus_pct",
                "points_per_1k_rent",
            ):
                assert math.isclose(
                    js_item[field], getattr(py_item, field), abs_tol=1e-9
                ), f"{sc['label']} {py_item.record.id}.{field}"

    csv_lines = js_payload["csvStandard"].split("\r\n")
    assert csv_lines[0].startswith("rank,name,borough,work_hub,")
    assert len(csv_lines) == 5  # header + 3 rows + trailing empty after CRLF
    assert '"SoHo, ""North"""' in js_payload["csvSpecial"]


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
