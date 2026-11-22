# HANDOFF — nyc-commute-value-atlas

**Status:** v0.1 complete and fixture-proven (`2026-11-22`).

## What Is Built

- **`data/fixtures/nyc_neighborhoods_benchmark.json`** — Dated (`2026-11-22`) 24-neighborhood cross-sectional benchmark fixture spanning Manhattan (6), Brooklyn (7), Queens (6), and the Bronx (5), explicitly badged `"Fixture-proven v0.1 benchmark snapshot"`.
- **`src/nyc_atlas/scoring.py`** — Pure stdlib Python 3.12 normalization (`0–100` cohort-anchored bounds), customizable composite livability weighting, exact closed-form OLS fair-value regression (`expected_rent = α + β · composite_score`), dollar/percent residuals, and Pareto frontier non-dominance flagging.
- **`src/nyc_atlas/fetch.py`** — Documented Socrata (`s666-h6b7`, `ereg-mcvp`, `erm2-nwe9`) and Citi Bike GBFS (`station_information.json`, `station_status.json`) public query builders, response summarizers, honest repository `User-Agent`, and dated JSON snapshot writer (`--dry-run` supported; never called in tests).
- **`src/nyc_atlas/render.py` -> `docs/index.html`** — Zero-CDN, responsive, light/dark-capable interactive static dashboard with live weight & max-rent sliders, borough filter pills, quick presets, pre-rendered + live-updating inline SVG scatter plot (OLS line + Pareto frontier + residual drop guides), sortable scorecard table, and explicit methodology & caveats section.
- **`.github/workflows/ci.yml`** — Runs `pytest` on Python 3.12 and verifies `docs/index.html` matches fresh generator output.

## Default Benchmark Findings (Fixture-Proven v0.1)

With default weights (`40% Transit / 35% Quietness / 25% Bike Access`):
- OLS fair-value fit: `expected_rent ≈ $1,514 + $27.79 × composite_score` (`R² = 0.40`, `RMSE = $668/mo`).
- 8 Pareto-frontier neighborhoods span all 4 boroughs from `$1,950/mo` (Fordham) through `$2,650/mo` (Sunnyside, `-$1,024/mo` fair-value residual) up to `$3,900/mo` (Long Island City) and `$4,150/mo` (Upper East Side).

## Verification Evidence

- **Fixture-proven:** All scoring math, OLS identities, Pareto invariants, offline fetcher parsers, HTML/SVG rendering, XSS escaping, `docs/index.html` freshness, and zero-leak checks pass via `python -m pytest`.
- **Unverified live:** Live Socrata/GBFS HTTP pulls in `src/nyc_atlas/fetch.py` are intentionally excluded from automated tests; run `PYTHONPATH=src python -m nyc_atlas.fetch --out-dir data/snapshots` manually to capture a live snapshot.

## Next Steps (v0.2 Candidates)

1. Add an NTA-2020 polygon-to-station spatial join so live `fetch.py` snapshots map directly into neighborhood-level `NeighborhoodRecord` rows (upgrading provenance from fixture-proven to live-snapshot).
2. Add a GitHub Pages deployment workflow once Pages is enabled on `docs/` in repository settings.
3. Incorporate optional public MTA peak-headway / bus-reliability metrics for transit-desert outer-borough neighborhoods.
