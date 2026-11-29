# Citi Bike study: completion handoff (written 2026-11-26)

Sequencing (Sam, 2026-11-26 03:17 EST): pingpong first, then "Citibike
study must be finished as well". This note is the finish criteria and the
durable state so the work resumes without rediscovery. "Finished" is not
claimed anywhere below. Push policy (Sam, 2026-11-29): always push to
GitHub whenever possible; do not ask for approval first.

## Durable state (as of HEAD af04811)

- 50/50 unique candidate IDs adjudicated (docs/causal-event-registry.md
  ledger): 40 EXECUTED, 1 TESTED-REJECTED (E1), 5 RESEARCHED-REJECTED,
  3 BLOCKED (A18, A19, E3), 1 PROSPECTIVE (A52).
- 137 result files under results/; tests 76/76 offline.
- Backups: git bundle v46 (3 Drive parts, hash-verified, fsck clean) +
  code archive v6 on stable Drive id 1F2Iszw8elaL6v2wGjYrEJ-j1E9qHsL5E.
- Watch: daily wake checks s3.amazonaws.com/tripdata for
  202611-citibike-tripdata.zip (or newer); on publication, run the
  A18/A19 pipeline (below), then refresh October-based flow/cost
  rollups if desired.

## NECESSARY gaps before the study can be called finished

N1. A18/A19 execution (blocked, watch armed). When 202611 tripdata
    publishes: build the 202611 station-day panel, run the two
    partial-stop-skip weekend designs (2026-11-13..16, 2026-11-20..23),
    update registry ledger and this file. Design is pre-registered in
    the registry; do not retune after seeing results.

N2. Proxy-grade corroboration (registry M1b) - DONE 2026-11-26 for the
    headline exposures; the rest carry the proxy label permanently by
    decision (Main 2026-11-26). A6 and A32-A39 are now
    OFFICIAL-CORROBORATED with contemporaneous MTA Weekender notices
    per detector weekend (registry "Proxy-exposure corroboration"
    section, URLs recorded). A1 already done; A2/A7/A9 press-supported.
    Remaining CANDIDATE-PROXY exposures (A2, A3, A5, A7, A9, A20-A31,
    A40, A41) keep the proxy label permanently in every final table.

N3. Cross-event synthesis - DONE 2026-11-26 (was the largest
    substantive gap). src/nyc_atlas/closure_synthesis.py ->
    results/closure_synthesis_2026-11-26.json, 12 tests, suite 88/88.
    Headline: north pool (k=12) +0.113 log1p (~+12%, se 0.020),
    heterogeneity not rejected, robust to non-overlapping subset
    (+0.140); south (k=2) comparability FAILS (Q p=0.008) - not pooled;
    pooled north ordinary-weekend coefficient +0.069 is a baseline
    adjustment (not a pretrend test) that the contrast removes; Holm
    survivors: south_jan2026, north_jul2026, north_jun2025_partial.
    11 run files carry a stale prose design block (numeric fields
    correct) - disclosed, artifacts frozen. Full detail in the
    registry's "Cross-event synthesis (2026-11-26)" section. The
    per-event reads remain exploratory proxy-treatment contrasts.

N4. Final consolidated report - DONE 2026-11-26:
    docs/causal-study-final-report-2026-11-26.md (question,
    data/provenance, inventory with grades, designs, estimates with
    diagnostics, rejections incl. E1 and A48, artifact-integrity
    disclosure, explicit limits, remaining work) plus forest plot
    docs/figures/closure_synthesis_forest.svg (stdlib generator
    src/nyc_atlas/closure_forest_plot.py, visually verified).
    REMAINING: Main reviews, then updates the user-facing File
    (gen 10, PRIVATE) - the File refresh is not yet done.

N5. Final-claim discipline - APPLIED 2026-11-26 in the N4 report:
    closure family reported as associations (proxy/corroborated
    exposures, post-hoc contrast, cross-event dependence partly
    modeled); A48 carries its failed pretrend with no null claim; Q
    non-rejection never stated as proof of a common effect; pooled SEs
    labeled with their exact unit and independence assumption, never
    "cluster-robust across events"; corroborated exposures upgrade the
    exposure grade only, never the causal claim.

## OPTIONAL future extensions (not required for "finished")

- A13/A14 YoY reference panels (2022-12, 2023-02..04, 2023-05..09 from
  the annual zips) to de-noise the two oldest price differentials.
- A52 member-ebike-cap study after its 2027 effective date.
- E3 expansion analysis if per-station install dating ever surfaces.
- Q-TRANSIT/Q-ROAD/Q-WEATHER/Q-POLICY/Q-SYSTEM queues beyond the 50.
- Refresh flow/cost/price-usage rollups with 202611+ tripdata.
- NJ per-minute fares, day-pass grouping refinements in bike_cost.

## What NOT to do

- Do not rerun the 18 weekend studies unchanged to look busy; results
  are deterministic from saved panels.
- Do not treat the 202611 watch as blocking N2-N5; those proceed from
  already-downloaded data.
- Always push to GitHub whenever possible; do not ask first (Sam, 2026-11-29).
- Do not publish or share the File/dashboard externally.
