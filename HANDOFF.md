# HANDOFF — NYC Commute & Value Atlas

Written 2026-11-29. Repository `SamuelJWebber/nyc-commute-value-atlas` (public), branch `main`.

## Open items (read first)

- **Visibility is Sam's call.** The repo is public and since 2026-11-26 holds the causal-event study (`results/`, 138 files) and `docs/backup-manifest.md`. Push policy changed by Sam on 2026-11-29: always push whenever possible, do not ask first (`docs/study-completion-handoff.md` updated). Sam said on 2026-11-29 to keep it public for now. Do not change visibility.
- **GitHub Pages is off** (the Pages URL answered 404 on 2026-11-29). Do not enable it without Sam.
- **Study item N1 is waiting on data.** A18/A19 (the two partial-stop-skip weekend designs) wait for the `202611` Citi Bike tripdata zip. The design is pre-registered in `docs/causal-event-registry.md`; do not retune it after seeing results.
- **Test-time rule mismatch.** CLAUDE.md rule 3 says pytest runs in under 2 seconds. It now takes about 25 s, and about 24 s of that is `tests/test_no_leaks.py` scanning 36 `results/station_day_*.json` files (about 6 MB each). Recorded only; the rule is Sam's to change.

## What the repo is

A pure-stdlib Python 3.12 pipeline plus a zero-CDN static dashboard (`docs/index.html`) comparing 24 NYC neighborhoods on transit reliability, 311 quietness, Citi Bike dock access and work-hub commute time against median 1BR asking rent. Rents come only from the labelled `Fixture-proven v0.2 benchmark snapshot` (2026-11-23); there is no allowed live rent source.

## Current state of `main`

- **v0.2 dashboard** (from 2026-11-23): four work hubs, transfer penalty `+5 min/transfer`, default weights 30/25/20/25 (Transit/Quietness/Bike/Commute), Pareto picks, OLS fair-value, client-side CSV export, Python-to-JS parity enforced by a Node test.
- **Causal-event study** merged in `d35fc16` (2026-11-26): `docs/causal-study-final-report-2026-11-26.md`, event registry, synthesis, 138 files under `results/`.
- **PR #1 merged on 2026-11-29** (ChatGPT's "Keep the chosen rent and commute limits"). A filtered CLI build now keeps its rent and commute caps on first paint. The published default page is unchanged except for one label line. Known nit: `--max-commute` is parsed as a float, so the first label can read `30.0m eff.`.
- **User-Agent fix (2026-11-29):** `src/nyc_atlas/g_closure_detection.py` sent `User-Agent: Mozilla/5.0` to data.ny.gov. It now sends `nyc_atlas.fetch.USER_AGENT`. `tests/test_user_agent.py` fails if any `.py` under `src/` or `tools/` contains `Mozilla/`, `AppleWebKit`, `Chrome/` or `Safari/`. The script itself was not run (it makes 35 monthly pulls); no live requests were made.

## Verification (2026-11-29, Linux)

- `python -m pytest`: **97 passed in about 25 s** (offline).
- `PYTHONPATH=src python -m nyc_atlas.fetch --dry-run`: exit 0.
- `PYTHONPATH=src python -m nyc_atlas.render --output /tmp/i.html`: identical to `docs/index.html`.
- `grep -rn Mozilla src tools`: no matches.

## Rules to keep

See `CLAUDE.md`: no leaks and noreply commit authors only; public datasets only; offline tests; Python-JS math parity; stdlib only. Commits must use the existing GitHub noreply author address (`git log -1 --format=%ae`).

## Parked, with reasons

- **v0.3 live snapshots on a schedule:** rents have no allowed live source (CLAUDE.md rule 2 bars gated real-estate sites), Pages is off, and nobody reads the page before May. Revisit if Pages goes on.
- **Per-hub transfer-penalty override (`+0` to `+10 min/transfer`):** waits for a user request.
- **Linking to the apartment hunt:** no link exists today, and the hunt's own goals say subway distance does not matter while this atlas ranks by subway commute.
- **The 36 `results/station_day_*.json` files (about 220 MB):** derived per-station daily counts; leave as they are.
