# HANDOFF — NYC Commute & Value Atlas (v0.2)

- **Repository:** `SamuelJWebber/nyc-commute-value-atlas` (branch `main`)
- **Snapshot:** `data/fixtures/nyc_neighborhoods_benchmark.json` (`Fixture-proven v0.2 benchmark snapshot`, dated `2026-11-23`, 24 NYC neighborhoods across 4 boroughs)
- **Built Dashboard:** `docs/index.html` (zero external CDNs, verified byte-for-byte against `build_dashboard()`)

## What Shipped in v0.2

1. **Work-Hub Commute Time & Transfer Penalty Layer (`src/nyc_atlas/scoring.py`, fixture JSON)**
   - Added `HubCommute(minutes, transfers)` and `hub_commutes` across all 24 neighborhoods for 4 NYC work hubs: `midtown_grand_central` (`Midtown / Grand Central`), `hudson_yards_penn` (`Hudson Yards / Penn`), `fidi_fulton` (`FiDi / Fulton St`), and `downtown_brooklyn` (`Downtown Brooklyn`).
   - Effective commute minutes apply `TRANSFER_PENALTY_MIN = 5.0` (`minutes + 5 * transfers`).
   - Added `commute_score`, `commute_hub`, `commute_minutes`, `commute_transfers`, `effective_commute_min` to `ScoredNeighborhood`, plus `hub_commute_bounds` to `NormalizationBounds` so sub-scores remain anchored per active hub under any filter.
   - Updated `ScoreWeights` defaults to **30% Transit / 25% Quietness / 20% Bike / 25% Commute Speed** (`0.30 / 0.25 / 0.20 / 0.25`) and added `hub` + `max_commute_min` filtering to `score_neighborhoods()` and `score_atlas()`.

2. **Interactive Dashboard Upgrades & CSV Export (`src/nyc_atlas/render.py`, `docs/index.html`)**
   - Added `#select-hub` dropdown (4 work hubs), `#slider-commute` weight slider, `#slider-max-commute` effective-commute cap slider, `Fast Commute` preset, 12-column scorecard with `Commute` score bar + `Eff. Commute` transfer breakdown, and `#download-csv` (**Download Filtered CSV**) client-side RFC-4180 export.
   - Rebuilt client JS scoring in `computeAtlas()` and `buildCsv()` with exact Python parity (`< 1e-9`), zero-weight `25%` equal fallback, and strict XSS HTML escaping.

3. **Verification & Node Parity (`tests/`)**
   - Updated `tests/test_scoring.py` and `tests/test_render.py`, adding cross-hub ranking shift tests, transfer penalty / `max_commute_min` filter tests, and automated **Node.js `vm` JS-vs-Python parity** across all 4 work hubs, custom weights, zero-weight fallback, multi-filters, and RFC-4180 CSV quoting.

## Default Benchmark Highlights (v0.2)

- **Midtown / Grand Central:** OLS `ŷ = $1,128 + 34.8·score` (`R² = 0.57`, `RMSE = $566`), #1 Composite `Long Island City` (`92.01`, `13m eff`), #1 Bargain `Sunnyside` (`-$1,203/mo`), 7 Pareto picks.
- **FiDi / Fulton St:** `Upper East Side` (`87.55`, `22m eff`) takes #1 Composite (`R² = 0.68`, `RMSE = $486`), 9 Pareto picks.
- **Downtown Brooklyn:** `Sunset Park` becomes #1 Bargain (`-$889/mo`, `+27.0%` value surplus), 8 Pareto picks.

## Verification Run Before Handoff

- `python -m pytest -v`: **22 passed** (offline, `~0.5s`; includes `test_no_leaks.py` and Node JS parity).
- `PYTHONPATH=src python -m nyc_atlas.render`: regenerated `docs/index.html` cleanly; matches `test_committed_docs_index_html_matches_fresh_build`.
- `PYTHONPATH=src python -m nyc_atlas.fetch --dry-run`: clean offline query inspection.

## Next Steps (v0.3 Candidates)

- Populate `data/snapshots/` from live `nyc_atlas.fetch` runs once a scheduled workflow is desired, keeping `data/fixtures/nyc_neighborhoods_benchmark.json` as the offline CI anchor.
- Add optional per-hub transfer-penalty override (`+0` to `+10 min/transfer`) in the workbench UI if user preference customization is requested.
