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

7. **Station flow imbalance (results/tripdata_202610_flow.json, 2026-11-25):** per-station departures minus arrivals from October 2026 tripdata, all-day and AM (07-09) / PM (16-19) peaks. This is rebalancing PRESSURE (where bikes drain/accumulate without intervention), NOT observed availability - dock empty/full rates need GBFS station status, and the availability collector is deliberately off. Rows missing an end station are skipped (5,071,577 of 5,085,486 October rides carry both endpoints). The pattern is the classic commute: residential stations (e.g. W 43 St & 10 Ave, East Village A/B) show strong AM-peak net outflow while job-center stations (9 Ave & W 33 St / Penn, E 47 St & Park Ave / Grand Central) show AM-peak net inflow. src/nyc_atlas/bike_flow.py, offline tests in tests/test_bike_flow.py.
8. **Capacity-normalized flow (results/tripdata_202610_flow_normalized.json, 2026-11-25):** October flow per dock (rides/dock/day, net as % of capacity), capacity from a ONE-SHOT GBFS station_information metadata read (not the held availability collector); tripdata legacy station IDs no longer match GBFS IDs, so matching is by nearest coordinate within 60m (2415/2442 matched, 27 unmatched recorded). Capacity drifted between October and the pull date, so per-dock values are approximate. Top turnover: Pier 61 at Chelsea Piers ~26.4 rides/dock/day, Cleveland Pl & Spring St ~25.3, Great Jones St ~23.6.
9. **Counterfactual ride costs (results/tripdata_202610_cost.json, 2026-11-25):** MARGINAL counterfactual pricing of October's rides, not actual revenue - computed from tripdata durations under the fare structure verified 2026-11-25 on citibikenyc.com/pricing + help articles (constants in bike_fares.py). Those fares took effect January 2026 (citibikenyc.com/pricechange2026), so they are also the fares October 2026 riders faced; the estimate is still counterfactual because real billing depends on plan details tripdata doesn't show (which membership, reduced-fare status, Bike Angels credits, classic-mode ebike rentals, day-pass grouping - no rider IDs) and on the NJ per-minute difference, none of which are modeled, computed per ride from tripdata durations with per-minute prices rounded up, member ebike capped at $5.40 for <=45-min rides touching Manhattan (NTA-2020 borough polygons). October: 5,087,442 rides with valid durations (923 skipped; cost rows don't require station IDs, so the count is slightly broader than the aggregate's 5,085,486; zero duplicate ride_ids). Marginal per-ride fees, membership fixed fee NOT amortised. Own-plan marginal fees: $19.53M total; mean per ride: member classic $0.17 (1.15M rides), member ebike $3.07 (3.03M rides, 282,727 cap-applied), casual classic $7.23 (199k rides), casual ebike $12.13 (708k rides). Counterfactual means for the same rides under the other plan in the JSON. Gaps: NJ per-minute difference not modeled, day-pass grouping impossible (no rider IDs), member 'classic mode' free ebike rides undetectable. Announced 2026-11-23 (NYC Mayor's Office): member ebike cap drops to $3.65 effective 2027-01-19 and key prices freeze through 2029-05-26 - recorded in bike_fares.ANNOUNCED_2027, not applied to October costing. Per-start-neighborhood rollup in the same JSON (curated 36-NTA atlas subset; 3.08M of 5.09M rides start outside it, labeled OUTSIDE_ATLAS_NEIGHBORHOODS): own-plan mean per ride ranges from ~$3.04 (East Village) to ~$4.31 (Bushwick), with ebike shares 65-78% - longer ebike commutes from the outer neighborhoods drive the highest per-ride fees. Subway comparison (MTA base fare $3.00, mta.info verified 2026-11-25; marginal fee per ride vs one fare, ignoring transfers/trip length/OMNY cap): member classic rides beat the subway on 99.5% of October rides, member ebike on 60.8%, casual rides never ($4.99 base exceeds $3.00 before any minutes); the ebike-heavy outer neighborhoods are lowest (Bushwick/Washington Heights/Riverdale ~51%). src/nyc_atlas/bike_cost.py, offline tests in tests/test_bike_cost.py.
10. **Price increases vs usage (results/price_usage_v1.json, docs/price-usage-results.md, 2026-11-25):** descriptive YoY event study of whether Citi Bike's repeated price increases (member ebike $0.17->$0.27/min over Jan 2024-Jan 2026; annual $219.99->$239 Jan 28 2026) coincided with usage changes or an ebike->classic shift. 17 months of published tripdata (Sep-Dec 2024, Jan-Apr + Sep-Dec 2025, Jan-Apr + Oct 2026, ~52M rides, schema-validated, group sums exact, skips 0.03-0.09%), same-calendar-month YoY contrasts, pre-event baseline Sep-Dec and post-event headline Feb-Apr with Jan 2026 as fractional-treatment transition. Bottom line: NO observed aggregate shift off ebikes (member ebike share rose YoY in every paired post-event month, +1.5 to +3.2pp), but share GROWTH decelerated (+3.8pp avg baseline vs +2.5pp headline) and usage levels fell YoY from Oct 2025 onward, BEFORE the Jan 2026 event. Weather (NOAA Central Park: Feb 2026 22.3" vs 7.1" snow) and total fleet (official reports: -23% YoY in Feb) moved the same direction; they are measured confounders, not statistical controls; bike-type fleet mix is unpublished; no rider IDs; system-wide pricing means no untreated comparison - price effects cannot be isolated. Annual membership counts grew through the window (127,973 Sep 2024 -> 135,386 Apr 2026); counts only, no churn inference. src/nyc_atlas/bike_price_usage.py, offline tests tests/test_bike_price_usage.py.

## Causal-event study

The consolidated final report on the 2024-2026 event-study program (G
weekend closures, PATH Hoboken, congestion pricing, fares, prices, F/M
swap, blizzard) is **docs/causal-study-final-report-2026-11-26.md**; the
full candidate ledger is docs/causal-event-registry.md. Headline:
north-segment G weekend closures show a consistent ~+11-12% weekend
ridership association at nearby stations (12 events, placebo-corrected,
not an established causal effect); the PATH Hoboken terminal closure
shows ~-64% at terminal stations with clean diagnostics.

## Repository Layout

```text
data/fixtures/nyc_neighborhoods_benchmark.json   # Dated v0.2 24-neighborhood fixture (4 hubs)
docs/index.html                                  # Self-contained GitHub Pages dashboard
src/nyc_atlas/
  scoring.py                                     # Normalization, 4-hub commutes, OLS, Pareto logic
  fetch.py                                       # Public Socrata & Citi Bike GBFS fetchers
  render.py                                      # Static HTML/SVG dashboard & CSV export builder
  bike_flow.py / bike_cost.py / bike_price_usage.py  # October 2026 tripdata analyses
  g_closure_detection.py & event modules      # Causal-event study (see docs/)
tests/
  test_scoring.py                                # Math identities, 4-hub commutes, OLS, Pareto checks
  test_fetch.py                                  # Offline query builders, parsers, snapshot IO
  test_render.py                                 # HTML/SVG, Node JS parity & CSV, XSS, freshness
  test_no_leaks.py                               # Zero local paths, personal emails, or secrets
.github/workflows/ci.yml                         # Python 3.12 pytest & dashboard freshness CI
```
