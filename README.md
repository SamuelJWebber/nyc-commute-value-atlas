# NYC Commute & Value Atlas

An interactive New York City neighborhood atlas comparing **day-to-day transit reliability, 311 street quietness, Citi Bike dock access, and multi-hub subway commute speed** against **median 1BR asking rent** across 24 neighborhoods in Manhattan, Brooklyn, Queens, and the Bronx.

> **Provenance (v0.2):** The bundled static dashboard (`docs/index.html`) is rendered from `data/fixtures/nyc_neighborhoods_benchmark.json` (**Fixture-proven v0.2 benchmark snapshot**, dated `2026-11-23`). Live Socrata and Citi Bike GBFS endpoint fetchers are implemented in `src/nyc_atlas/fetch.py` for manual dated snapshots and are never invoked during tests.

## Key Features

- **Pure Python 3.12 stdlib engine (`src/nyc_atlas/scoring.py`)**
  - Cohort-anchored min-max normalization (`0–100`) for **Transit Reliability** (MTA wait assessment + inverse major incident rate), **Street Quietness** (inverse NYC 311 noise, heat/hot-water, and construction density per 1k residents), **Bike Access** (Citi Bike balanced-dock availability + station density per km²), and **Commute Speed** (inverse effective commute minutes = raw minutes + `5` min/transfer per active work hub).
  - Supports **4 major NYC work hubs**: **Midtown / Grand Central**, **Hudson Yards / Penn**, **FiDi / Fulton St**, and **Downtown Brooklyn**.
  - Customizable 4-component composite livability weighting (default `30% / 25% / 20% / 25%`) with exact validation and normalization.
  - Closed-form **OLS fair-value rent regression** (`expected_rent = α + β · composite_score`) yielding dollar and percentage value residuals (`actual − expected`).
  - Exact **Pareto frontier** non-dominance flags identifying neighborhoods that maximize livability for a given asking rent (or minimize rent for a given livability score).
- **Self-contained interactive static dashboard (`docs/index.html` via `src/nyc_atlas/render.py`)**
  - Zero external CDN dependencies — ready for GitHub Pages out of the box.
  - Live **Work Hub** selector, 4 priority weight sliders (**Transit Reliability**, **Street Quietness**, **Bike Access**, **Commute Speed**), **Max Median 1BR Rent** and **Max Effective Commute** filters, borough toggles, and quick presets that recompute composite scores, OLS fair-value line, and Pareto frontier client-side identically to Python (`< 1e-9` verified via Node.js).
  - Pre-rendered and live-updating **inline SVG scatter plot** with borough colors, OLS fair-value line, Pareto frontier polyline, residual drop guides, and accessible hover/keyboard tooltips.
  - **Sortable 12-column neighborhood scorecard table** with click-to-inspect transfer/311/subway breakdowns, light/dark theme toggle, and a **Download Filtered CSV** export button (RFC-4180 client-side Blob download).
- **Documented live public data fetchers (`src/nyc_atlas/fetch.py`)**
  - Queries only public, redistributable endpoints with an honest repository `User-Agent`:
    - MTA Subway Wait Assessment (`data.ny.gov`, `s666-h6b7`)
    - MTA Subway Major Incidents (`data.ny.gov`, `ereg-mcvp`)
    - NYC 311 Service Requests (`data.cityofnewyork.us`, `erm2-nwe9`)
    - Citi Bike GBFS (`gbfs.citibikenyc.com/gbfs/en/station_information.json` & `station_status.json`)
  - Writes deterministic dated JSON snapshots (`--dry-run` prints resolved queries without network traffic).

## Quickstart

Requires Python 3.12+ (pure standard library; only `pytest` is needed for tests).

```bash
# Run the full test suite (offline, fast, zero network calls)
python -m pytest

# Regenerate the static interactive dashboard at docs/index.html
PYTHONPATH=src python -m nyc_atlas.render

# Inspect live public endpoint URLs without making network calls
PYTHONPATH=src python -m nyc_atlas.fetch --dry-run

# Optional: pull a dated live public snapshot manually
PYTHONPATH=src python -m nyc_atlas.fetch --out-dir data/snapshots
```

## Methodology & Caveats

1. **Anchored sub-scores under filters:** Sub-score min-max bounds are anchored per work hub across the full 24-neighborhood benchmark cohort so lowering the rent or commute ceiling or selecting one borough does not distort individual sub-scores, while OLS fair value and Pareto dominance refit live across the active filtered neighborhoods.
2. **Work-hub transfer penalty:** Effective commute adds a heuristic `+5` minutes per required subway transfer (`effective_min = minutes + 5 * transfers`) across Midtown / Grand Central, Hudson Yards / Penn, FiDi / Fulton St, and Downtown Brooklyn.
3. **Asking rent ≠ stabilized renewal rent:** Asking-rent benchmarks track newly listed 1BR units rather than rent-stabilized renewals.
4. **311 complaint density:** 311 filings reflect both physical conditions and neighborhood reporting propensity.
5. **Citi Bike geographic footprint:** Outer-borough neighborhoods outside Citi Bike's core expansion grid score near zero on Bike Access by design; reduce the Bike Access slider if bike share is irrelevant to your commute.
6. **Unmeasured amenities:** OLS residuals measure rent relative to the four scored dimensions only, not school zones, waterfront views, or park frontage.

## Repository Layout

```text
data/fixtures/nyc_neighborhoods_benchmark.json   # Dated v0.2 24-neighborhood fixture (4 hubs)
docs/index.html                                  # Self-contained GitHub Pages dashboard
src/nyc_atlas/
  scoring.py                                     # Normalization, 4-hub commutes, OLS, Pareto logic
  fetch.py                                       # Public Socrata & Citi Bike GBFS fetchers
  render.py                                      # Static HTML/SVG dashboard & CSV export builder
tests/
  test_scoring.py                                # Math identities, 4-hub commutes, OLS, Pareto checks
  test_fetch.py                                  # Offline query builders, parsers, snapshot IO
  test_render.py                                 # HTML/SVG, Node JS parity & CSV, XSS, freshness
  test_no_leaks.py                               # Zero local paths, personal emails, or secrets
.github/workflows/ci.yml                         # Python 3.12 pytest & dashboard freshness CI
```
