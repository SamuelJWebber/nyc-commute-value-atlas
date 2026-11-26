# Citi Bike causal-event study: final consolidated report

Date: 2026-11-26. Status: FINAL REPORT on current data (HEAD after N2/N3).
One explicit prospective follow-up remains: the November 2026 tripdata
watch (N1, see "What remains"). This document supersedes the scattered
result notes; the registry (docs/causal-event-registry.md) remains the
full ledger and provenance record.

Final-claim discipline (handoff N5): every causal-flavored sentence below
either traces to a design that passed its diagnostics and is quoted with
its diagnostics, or is explicitly labeled association/exploratory. No
"no effect" claim is made from an interval that covers zero, and no
effect claim rests on a proxy exposure without saying so.

## 1. Question

Did discrete, dated events in New York transit and Citi Bike pricing
2024-2026 move Citi Bike usage - and can any of those movements be
isolated as effects rather than associations? Events studied: G train
segment closures (the largest family), the PATH Hoboken Terminal
closure, congestion-pricing launch and pause, the 2026 subway fare
increase, Citi Bike's own price increases, the F/M route swap, and the
February 2026 blizzard.

## 2. Data and provenance

- Citi Bike public tripdata (s3.amazonaws.com/tripdata), one monthly zip
  per month, streamed and deduplicated by ride_id (zero duplicates in
  every month used). Study JSONs record input zip sha256 hashes (e.g.
  E2's four input zips). Station-day panels saved under
  results/station_day_*.json; every run reads saved panels, no run
  rebuilds them.
- Treatment source for the closure family: official MTA ridership data
  via the closure detector (results/g_closure_detection.json). Citi
  Bike outcomes never define treatment (endogeneity guard).
- Exposure corroboration: contemporaneous official MTA Weekender
  notices, fetched 2026-11-26 (registry "Proxy-exposure corroboration"
  section, 9 pages with URLs).
- Context data: Kaggle GBFS availability archive (2-minute dock status,
  2024 and 2026-01-01..2026-09-27 only); NOAA ACIS Central Park weather;
  official monthly operating reports (total fleet, memberships); fares
  verified on citibikenyc.com and mta.info (2026-11-25).
- Known structural gaps (registry "What the data cannot do"): no rider
  IDs, no trip GPS, no availability outside the Kaggle windows, no
  e-bike/classic fleet split.

## 3. Event inventory and grades

50 unique candidate IDs adjudicated (registry ledger, exact counts):
- 40 EXECUTED (results on disk), 1 TESTED-REJECTED (E1),
  5 RESEARCHED-REJECTED (A4, A8, A10, A11, A12 - official ridership
  shows those planned weekends did not close G-only stations),
  3 BLOCKED (A18, A19 - 202611 tripdata not yet published; E3 -
  per-station install dating unavailable), 1 PROSPECTIVE (A52 - 2027
  fare-cap change, never to be reported as a completed study).

Exposure grades after N2 (2026-11-26):
- OFFICIAL-CORROBORATED (contemporaneous MTA notices checked per
  detector weekend): A1 (MTA Weekender content verified earlier) and
  A6, A32-A39 (N2, 2026-11-26).
- MEDIA-SUPPORTED, NOT official-confirmed: A2, A7, A9 (press
  announcements only; official segment/window confirmation not done).
  They keep the proxy label.
- RIDERSHIP-ONLY PROXY (permanent, by scope decision): A3, A5,
  A20-A31, A40, A41 - exposures inferred from MTA ridership patterns
  only.
- Ledger consistency: the registry's CANDIDATE-PROXY set is A2, A3,
  A5, A7, A9, A20-A31, A40, A41 (A6, A32-A39 moved to
  official-corroborated; A1 was already official). Everything outside
  the official-corroborated set carries the proxy label in every final
  table.
- Grades describe the EXPOSURE, never the estimate's causality.

## 4. Designs

- Weekend-closure DiD (17 executed runs, 16 unique events): station-day
  panel, log1p(rides) ~ treated x closure_day + treated x
  other_weekend_day + station FE + date FE; treated = bike stations
  within 250m of the closed G-only stops; controls >1000m from every G
  stop (spillover buffer excluded); SEs clustered by station within each
  run. Contrast reported throughout is the design-corrected
  b_closure - b_other_weekend (closure increment relative to ordinary
  weekends at the same stations), SE from the joint covariance. This
  contrast was chosen after initial model review - it is NOT
  pre-declared. b_other_weekend doubles as the in-window placebo.
- PATH Hoboken (A49): same family of design around the corroborated
  2025-01-30..02-25 terminal closure, radii 250m/500m, plus a
  400-draw pseudo-treatment randomization check (seed recorded).
- Congestion pause (A48): CBD vs non-CBD DiD around the 2024-06-05
  expectations-only announcement, with a pretrend placebo.
- Descriptive designs (no causal claims by construction): E2 congestion
  launch and E5 fare increase (before/after with reference groups and
  YoY references, no inference intervals), A13-A17 price differentials
  and the price/usage YoY study, A51 F/M swap, A50 blizzard.

## 5. Estimates with diagnostics

### 5.1 G weekend closures (16 unique events; synthesis of 2026-11-26)

results/closure_synthesis_2026-11-26.json (module
src/nyc_atlas/closure_synthesis.py, offline, sha256 of every input
recorded; 12 tests, suite 88/88). 19 result files = 16 unique primary
events + 1 duplicate file (g_weekend_2025_north_did.json = julaug2025,
excluded) + 2 sensitivity variants (excluded from primary pools).

North segment (6 G-only stops Court Sq - Bedford-Nostrand), 12
full-closure events 2024-2026:
- Fixed-effect inverse-variance pool: +0.113 log1p (se 0.020,
  ~+12.0% rides, 95% CI [+0.073, +0.153]). Cochran's Q p=0.33,
  I2=0.12: homogeneity is not rejected - this is NOT proof of a common
  effect. Random-effects (DL): +0.112, 95% prediction interval
  [+0.042, +0.183]. All pooled SEs combine per-run within-run
  station-clustered SEs under a cross-event independence assumption;
  they are not cluster-robust across events and are not labeled as such.
- Dependence check: maximal non-overlapping-window subset (6 events):
  +0.140 (se 0.026), consistent with the full pool. This removes
  calendar-window overlap only; it does not cluster station-level or
  serial dependence.
- Sign consistency: 10 of 12 positive, exact two-sided p=0.039.
- ORDINARY-WEEKEND BASELINE ADJUSTMENT (not a pretrend test): the
  pooled ordinary-weekend coefficient is +0.069 (se 0.022, CI excludes
  zero; Q p=0.99). In the observed comparison windows, treated
  north-segment stations show higher ordinary-weekend rides relative to
  their weekdays than the controls do. The design-corrected contrast
  subtracts exactly this, so raw closure-vs-weekday reads run higher
  (febmar2026 raw +0.244 vs corrected +0.235; jul2026 raw +0.298 vs
  corrected +0.188). This coefficient is a baseline adjustment, not a
  parallel-trends check: no event-study leads or pre-period test was
  run on these closure runs, so no parallel-trends claim is made. No
  single event's ordinary-weekend CI excluded zero; the pooled one
  does.
- Multiplicity: Holm across all 16 primary contrasts. Survivors at
  0.05: south_jan2026, north_jul2026, north_jun2025_partial.

South segment (Bedford-Nostrand - Hoyt-Schermerhorn), 2 events:
- Comparability FAILS (Q p=0.008, I2=0.86): south_jan2026 +0.481
  (se 0.104, CI [+0.276, +0.685]; exposure OFFICIAL-CORROBORATED) vs
  south_may2026 -0.534 (se 0.369, CI [-1.256, +0.189]). They are NOT
  pooled. The south segment has two disagreeing events, one precise and
  positive, one imprecise and negative; nothing segment-level is
  established. Both south placebos are individually nonzero in opposite
  directions (-0.135 and +0.162), so raw reads there are especially
  misleading.

Standalone (never pooled):
- clintonhill_febmar2025 (different geography): +0.068 (se 0.044,
  CI [-0.019, +0.155]); its placebo is +0.204 (CI excludes zero) - the
  corrected contrast is the only honest read there.
- north_jun2025_partial (partial closure, 7 treated stations):
  +0.201 (se 0.062).

Reading of 5.1 as a whole: a consistent positive closure-weekend
ASSOCIATION at north-segment stations (~+11-12% rides) that persists
after the ordinary-weekend baseline adjustment, and is stable across
the heterogeneity check, a window-overlap subset, and the sign
distribution. Parallel trends are untested here (no leads/pre-period
test), which is a further reason this is not a causal claim. Because exposures are proxy or (now)
official-corroborated but the contrast is post-hoc and cross-event
dependence is only partly modeled, this is an association, not an
established causal effect of the closures.

### 5.2 PATH Hoboken Terminal closure (A49) - the study's best-identified design

Closure coefficient -1.029 log1p (se 0.030, CI [-1.087, -0.971],
~-64% rides) at the 2 terminal bike stations during the corroborated
closure window; fake-closure pretrend placebo +0.013 (se 0.070: no
significant pre-difference detected, which is not proof of parallel
trends); 400-draw
pseudo-treatment randomization p=0.0025 (interpretation on file:
empirical placebo rank, exchangeability not guaranteed); reopening
coefficient -0.094 (se 0.053). Labels: exploratory,
few-treated-cluster inference (2 treated stations). Strongest
localization in the study, with a tiny treated cohort stated plainly.

### 5.3 Congestion-pricing pause (A48) - diagnostics FAILED, no claims

Pause coefficient -0.007 (se 0.020, CI [-0.046, +0.032]) but the
pretrend placebo is -0.098 (se 0.018, CI [-0.134, -0.062]): the design
fails its own diagnostic. No effect claim and no no-effect claim is
made from this run.

### 5.4 Descriptive results (associations by construction)

- E2 congestion launch (Jan 2025): CBD stations -32.7% rides vs
  -36.3% all-outside and -36.2% Manhattan-north controls (pct DiD
  +3.4-3.6pp). Entangled with the A15 price increase the same week;
  YoY reference documented but does not resolve the entanglement.
- E5 subway fare increase (Jan 2026): near-subway pct DiD -1.87% vs
  -2.06% in the 2025 treated-baseline window (difference +0.19pp);
  entangled with Citi Bike's own January 2026 price increases.
- A13-A17 price differentials + price/usage YoY study
  (docs/price-usage-results.md): NO observed aggregate shift from
  e-bikes to classic bikes after the January 2026 increase (member
  e-bike share kept rising: Feb +3.2pp, Mar +1.5pp, Apr +2.8pp YoY).
  E-bike-share growth decelerated vs its pre-event pace (+3.8pp
  baseline vs +2.5pp post, association only). Usage declines predate
  the price event and move with measured confounders (colder/snowier
  winter, fleet shrinkage e.g. Feb -23% total fleet YoY). Price effects
  are NOT isolated anywhere in this program - system-wide changes have
  no untreated group.
- A51 F/M swap (Dec 2025) and A50 Feb 2026 blizzard: descriptive
  only, limits recorded in the result JSONs. The saved A50 series
  covers nine SN-flag days 2026-02-01..03-15; two distinct episodes
  appear in it and are cited separately in the user-facing File:
  2026-02-06 (45,024 rides vs 67,457 weekday baseline, ratio 0.667,
  outside the official storm window) and the official storm window
  itself (2026-02-22 Sun: 19,029 rides, ratio 0.356; 2026-02-23 Mon:
  zero rides recorded systemwide, consistent with the travel ban
  9pm Feb 22 - noon Feb 23, not independently verified).

## 6. Rejections and failures (kept visible)

- E1 (G summer 2024 shutdown): TESTED-REJECTED. Almost every G stop
  closes in some phase, so no never-treated comparison exists; the
  pilot's comparison is invalid on all three phase windows.
- A48: pretrend diagnostic FAILED (5.3). Its tight interval is
  reported with the failure, never as a null finding.
- A4, A8, A10, A11, A12: RESEARCHED-REJECTED - planned closures the
  official ridership record shows did not happen on G-only stations.
- Artifact integrity: 11 of the 19 weekend-run result files carry a
  stale prose `design` block copied from the julaug2025 run (10 of 16
  primary events + 1 sensitivity variant). The prose describes the
  wrong cohort; the numeric fields (window, closure_days, estimates)
  are verified per-file correct. Artifacts are frozen - the defect is
  disclosed here and flagged per-file in the synthesis output's
  artifact_notes, not silently rewritten. When reading any run JSON,
  trust its numeric fields, not its prose block.

## 7. Limits (applies to everything above)

1. Closure-family estimates are associations: proxy or corroborated
   exposures, post-hoc contrast choice, cross-event dependence only
   partly modeled (no saved cross-run covariance), pooled SEs not
   cluster-robust across events.
2. Multiplicity: 16 primary closure contrasts plus the wider program;
   the family-wise statement is the Holm adjustment in 5.1, and
   per-event unadjusted CIs should not be quoted as findings.
3. No rider IDs, no trip GPS, availability only inside the Kaggle GBFS
   windows (2024, 2026-01-01..09-27), no e-bike/classic fleet split.
4. Price and fare events are system-wide: no untreated comparison
   exists, so no price effect is isolated anywhere in this study.
5. The detector cannot see F-shared-segment closures; south-segment
   rejections are scoped accordingly.

## 8. What remains

- N1 (prospective, watch armed): when 202611 tripdata publishes, run
  the pre-registered A18/A19 partial-stop-skip weekend designs
  (2026-11-13..16, 2026-11-20..23) without retuning. Daily wake checks
  the listing; the watch is not a blocker of this report.
- A52 (member e-bike cap change, effective 2027): prospective only.
- Optional extensions (registry): A13/A14 YoY reference panels,
  Q-TRANSIT/Q-ROAD/Q-WEATHER/Q-POLICY/Q-SYSTEM queues, rollup refresh.
- GitHub push of this repository: pending Sam's explicit approval
  (asked 2026-11-25 20:56, no reply as of this report).

## 9. Bottom line

- Strongest study finding, with its design limits: the PATH Hoboken
  closure association (-64% at the 2 terminal bike stations; no
  significant pre-difference detected in the fake-closure placebo,
  which is not proof of parallel trends; randomization check
  p=0.0025). Its limits are explicit:
  2 treated stations, few-treated-cluster inference, exploratory label;
  it is the study's best-identified association, not an unqualified
  established causal effect.
- Consistent association, honestly bounded: north-segment G weekend
  closures coincide with ~+11-12% higher weekend rides at nearby
  stations after adjusting for the higher ordinary-weekend level those
  stations had in the observed comparison windows; stable across 12
  events; parallel trends untested; not a proven causal effect.
- Not established: anything segment-level for the south G segment
  (two events disagree); any price or fare effect (no untreated
  group); anything from A48 (failed diagnostic); the summer 2024
  shutdown (invalid comparison).
