# Working rules — nyc-commute-value-atlas

Read `HANDOFF.md` next for the current verified state of the repository.

## Purpose & Design Discipline

This repository builds a transparent, pure-stdlib Python 3.12 pipeline and static GitHub Pages dashboard (`docs/index.html`) comparing NYC neighborhood transit reliability, 311 street quietness, and Citi Bike dock access against median 1BR asking rent.

## Hard Rules

1. **Zero leaks in tracked files or commits.**
   - Never commit local filesystem paths, personal email addresses, API keys, or tokens.
   - `tests/test_no_leaks.py` enforces this across the working tree and git commit history.
   - All commits must use a GitHub noreply author email.
2. **Strictly public, redistributable datasets & honest provenance.**
   - Only reference public Socrata (`data.ny.gov`, `data.cityofnewyork.us`), Citi Bike GBFS (`gbfs.citibikenyc.com`), and public rent benchmark schemas.
   - Never scrape gated real-estate websites or redistribute proprietary listing dumps.
   - Always label benchmark fixture outputs transparently as `"Fixture-proven v0.1 benchmark snapshot"`. Never present fixture numbers as live scraped measurements.
3. **Never hit the network from tests.**
   - `pytest` must remain 100% offline, deterministic, and fast (< 2 seconds).
   - `src/nyc_atlas/fetch.py` is tested exclusively via pure unit tests and injected mock openers.
4. **Python ↔ Browser math parity.**
   - Any change to normalization bounds, composite weighting, OLS fair-value regression, or Pareto dominance in `src/nyc_atlas/scoring.py` must be mirrored identically in the embedded JavaScript in `src/nyc_atlas/render.py`, and `docs/index.html` must be regenerated (`PYTHONPATH=src python -m nyc_atlas.render`).
   - `tests/test_render.py` enforces that committed `docs/index.html` matches a fresh render.
5. **Zero external runtime dependencies.**
   - Keep `src/nyc_atlas/` pure Python 3.12 stdlib and `docs/index.html` zero-CDN self-contained HTML/CSS/SVG/JS.
