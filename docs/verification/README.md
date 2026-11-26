# Verification ledger

What "verified" means per study, exactly. Three levels, narrowest claims only:

1. **End-to-end raw-input rerun** - fresh download of the official raw files,
   hashes recorded, panels rebuilt, study re-executed, outputs compared to the
   committed results. Same committed code: a reproduction, NOT an independent
   re-implementation.
2. **Independent recomputation (computation-integrity)** - headline numbers
   re-derived from the saved panel/result files by separately written check
   code (different loops, same inputs). Catches pipeline/wiring bugs in the
   headline computation. Says nothing about causal validity, and does not
   re-run the raw-data aggregation.
3. **Traceable** - committed script + saved result file exist; no separate
   re-derivation has been done.

## Level per run

| Run | Candidates | Result files | Level |
|-----|-----------|--------------|-------|
| 6 (r250) | A49 | results/path_hoboken_2025_did_r250.json + inference | 1 - end-to-end raw-input rerun 2026-11-25, exact match (a49-rerun-20261125.md). r500 + figures: level 2 as of 2026-11-25 (checks/a49_hoboken_check.py): r500 FE coefs/SEs/groups, inference weekly_gap_path (14 weeks), single-regressor actual_closure_coef, RI null stats within seed tolerance, joint pretrend Wald all PASS; both figures pixel-inspected against recomputed source values |
| 19 | A15-A17 | results/price_diffstudy_v1.json | 2 - window means re-derived from price_usage_v1.json by separate check code 2026-11-25 (checks/run19_price_windows_check.py) |
| 20 | A51 | results/fm_swap_2025_did.json | 2 - 53ST_UP pre mean re-derived from saved panels 2026-11-25 (checks/run20_fm_swap_check.py) |
| 21 | E2 | results/e2_congestion_2025_did.json | 2 - CBD group count + pct change re-derived 2026-11-25 (checks/run21_e2_cbd_check.py) |
| 22 | E5 | results/e5_fare_2026_did.json | 2 - near-subway group count + pct change re-derived 2026-11-25 (checks/run22_e5_near_check.py) |
| 23 | A13, A14 | results/price_diffstudy_v1.json | 2 - pre/post + YoY window means re-derived from price_usage_v1.json 2026-11-25 (checks/run23_a13a14_yoy_check.py) |
| 24 | E2 YoY | results/e2_congestion_2025_did.json | 2 - pct-change differentials (event + year-ago windows) re-derived from station-day panels by separate code 2026-11-25 (checks/run24_e2_yoy_check.py) |
| 1-5, 7-18 | E1 pilot, A1-A9, A20-A41, A48, A50 | results/g_weekend_*.json, congestion_pause_2024_did.json, blizzard_2026_descriptive.json | 2 - independently recomputed 2026-11-25: checks/gweekend_check.py (18/18 cohorts incl. FE coefs, cluster SEs, contrasts, group sizes), checks/pause_a48_check.py, checks/blizzard_a50_check.py; all PASS. E1 pilot file g_weekend_2025_north_did.json verified numerically identical to g_weekend_north_julaug2025_did.json (same design), covered by the same check. |

## Input provenance for panels built 2026-11-25

- E2 (202411, 202412): input zip sha256 recorded inside
  results/e2_congestion_2025_did.json (input_sha256 field).
- A13/A14 panel (202311-202410 incl. 202312, 202401-202408, all built):
  results/a13a14_input_provenance.txt.

## Notes on A49 verification (2026-11-25)

- The inference module (src/nyc_atlas/path_hoboken_inference.py) fits a
  SINGLE-regressor model (closure dummy only; no reopen / pretrend columns)
  on the same treated + >1000m-control sample. Its actual_closure_coef
  (-0.9846) is therefore not the study's 3-regressor headline closure
  coefficient (-1.0292). Both are correct under their own specs; the RI is
  internally consistent (actual and all null fits share the single-regressor
  spec). The check reproduces both numbers exactly under their respective
  specs.
- RI null distribution stats are seed-dependent (module seed 20251125, check
  seed 7): committed null_mean=0.0343 null_sd=0.1072, check 0.0235/0.1080;
  both give an extreme tail (p <= 0.0025). Conclusion unchanged.
- Weekly-gap figure: all 14 bar heights match committed weekly_gap_path to
  visual precision (~0.01). Relabeled 2026-11-25 after review: red is now
  derived from the official closure window (weeks with >=3 closure days:
  W05-W08) instead of hardcoded indices, and every bar is annotated with its
  day count and closure-day count (W09: 6d with 1 closure day; W14: 1d).
  Values unchanged; labels regenerated and pixel-inspected.
- Daily-means figure: treated/control log1p spot values at 2025-01-15,
  2025-02-10, 2025-03-15 match recomputation to ~0.01; shaded band spans the
  official closure window 2025-01-31..2025-02-24; legend n=2 treated / n=67
  controls matches the r250 groups.
