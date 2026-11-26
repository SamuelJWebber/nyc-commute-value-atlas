# Causal event registry: discrete shocks for Citi Bike identification

Purpose (Sam, 2026-11-25): "We need like discrete changes to use to prove
causal links" - own prices, bike availability, substitute prices (gas,
subway fares), subway access, road closures. This registry inventories
candidate shocks, ranks their identification strength, and records what the
available data can and cannot identify. Identification strength is about
design, never a promise of proof.

Outcome data for all events: published monthly tripdata (station-level,
daily resolution via src/nyc_atlas/bike_station_day.py). Usage (rides/day)
is directly observable; mileage is NOT - only a straight-line station-pair
distance proxy and trip duration. Every entry lists confounds; none is
confound-free.

## Rating scale (design-candidate promise, NOT validated identification)

Ratings describe how promising a design CANDIDATE looks before diagnostics.
A rating is never a validated identification claim: every candidate must
pass pretrend, placebo and held-out-validation diagnostics first, and the
status line records what happened when it was tested.

- STRONG candidate: sharp date/time, clear exposed group, credible
  comparison group in the same data, plausibly exogenous timing.
- MODERATE candidate: real discrete event but anticipation, simultaneity
  or comparison-group problems need explicit handling.
- WEAK candidate: system-wide or entangled with another shock; usable only
  as a covariate or with a differential-intensity design.

## Registry

### E1 - G train summer 2024 shutdown - STRONG candidate - PILOT TESTED, comparison INVALID
- What: 24/7 segment closures for CBTC signal work, three phases.
- Dates (exact, official): Phase 1 Fri 2024-06-28 21:45 to Fri 2024-07-05
  21:45, no G between Court Sq and Nassau Av. Phase 2 Fri 2024-07-05 21:45
  to Sun 2024-08-11 20:30, no G between Court Sq and Bedford-Nostrand Avs.
  Full-line gap Sun 2024-08-11 20:30 to Mon 2024-08-12 04:00. Phase 3
  Mon 2024-08-12 04:00 to Tue 2024-09-03 05:00, no G between
  Bedford-Nostrand Avs and Church Av.
- Geography/mechanism: Greenpoint + north Brooklyn lose their only subway
  link per segment; 160k daily G riders (MTA). Mode shift to bike share.
- Comparison: not-yet-treated phase segments; external stations away from
  the G corridor with spillover buffers. NOTE: almost every G stop is
  closed in some phase; only boundary/terminus stations stay served - no
  large never-treated G set exists.
- Data: station-day tripdata May-Oct 2024 (pre-trends + phases + post).
- Confounds: MTA free shuttle buses (dampen shift); Jul 10 2024 Citi Bike
  price hike mid-window (system-wide, but exposure can differ by rider/bike
  mix - test heterogeneity, do not assume equal); Citi Bike rebalancing;
  station openings/closures in window (tracked via first/last active dates);
  weekday/holiday/weather differences (Jul 4, Labor Day, NOAA daily).
- Source: https://www.mta.info/article/service-changes-g-line-summer-2024
- Status: PILOT TESTED (results/g_pilot_eventstudy_*.json,
  results/g_pilot_matching_c1_r250.json). Diagnostics FAILED: pretrend
  rejection at 250m, cohort-2 placebo failure, no effect surviving 500m +
  group-trend robustness, and matched-control validation failure (matched
  controls diverge from treated in held-out pretreatment weeks).
  Observed Greenpoint ridership increases during the phase-1 week are
  labeled ASSOCIATIONS ONLY, not causal effects. Recorded design limits:
  tiny treated cohorts (11-12 stations at 250m), differential local
  trends not removable by pretreatment matching, station clustering
  understating common-shock dependence, dock saturation capping
  measurable ridership, no rider IDs.

### E2 - Congestion pricing launch - MODERATE
- What: first US cordon toll; $9 peak E-ZPass for cars entering Manhattan
  below 60th St (Congestion Relief Zone).
- Date (exact, official): 2025-01-05 00:00:01.
- Geography/mechanism: driving into the CBD gets more expensive; potential
  mode shift to transit and bike share inside the zone.
- Comparison: Citi Bike stations inside vs outside the CRZ (60th St
  boundary is sharp and station-level).
- Confounds: ANTICIPATION - program paused Jun 2024, revived Nov 2024 at
  the $9 rate, so pretrends are contaminated; Citi Bike's own Jan 6 2025
  price increase lands ONE DAY later (system-wide but entangles the
  window); winter seasonality (YoY same-station baseline needed).
- Source: https://www.mta.info/press-release/new-york-joins-world-cities-launch-of-first-nation-program-deliver-cleaner-air-less
- Status: verified facts; design not yet built.

### E3 - Citi Bike service-area expansion - MODERATE candidate (supply side; supply-shock label PREMATURE)
- What: 250+ new stations, 2,900 bikes (~half ebike), Bronx (Norwood,
  Riverdale), Brooklyn (Brownsville, East New York, Kensington, Bay Ridge),
  Queens (west of Flushing Meadows), plus infill docks in busy areas.
- Dates: announced 2024-12-13; installations BEGIN fall 2025. Per-station
  ACTIVATION dates are recoverable from tripdata (first day a station
  shows trips = first_active), but that is an activation PROXY: it is not
  a verified installation or go-live date, sparse trips can delay it, and
  a station's last trip is NOT evidence of closure or removal.
- Geography/mechanism: access shock - new docks make riding possible where
  it was not; also adds supply (bikes), which is a treatment in itself.
- Comparison: similar neighborhoods without new stations (propensity-style
  matching on baseline density); phased roll-out gives staggered timing.
- Confounds: site selection is demand-driven (the core endogeneity: new
  stations go where ridership was already growing, and the activation
  proxy is coupled to the outcome itself, so a strong supply-shock label
  is premature without siting-model controls); simultaneous fleet-size
  changes.
- Source: https://www.nyc.gov/mayors-office/news/2024/12/mayor-adams-major-expansion-citi-bike-service-outer-boroughs-ridership-continues
- Status: verified announcement; needs per-station install dating from
  tripdata (supported by existing panels) + status research on completion.

### E4 - Citi Bike price path (four increases) - WEAK standalone
- Events (verified, sources in docs/price-usage-design.md): 2024-01-04,
  2024-07-10, 2025-01-06, 2026-01-05 + 2026-01-28 (annual fee).
- System-wide: no untreated NYC group. Candidate differentials: NJ rates
  (separate JC files, unresolved 2025 coverage), member vs casual
  intensity, e-bike vs classic intensity. Already covered descriptively in
  the delivered price/usage analysis; causal upgrade only via a
  differential-exposure design.

### E5 - Subway/bus base fare $2.90 -> $3.00 - WEAK candidate standalone
- What/date: MTA Board approved 2025-09-30; effective 2026-01-04
  (VERIFIED 2026-11-25 against the NYCTA Passenger Tariff effective
  January 4, 2026 and mta.info/fares-tolls/2025-changes).
- Mechanism: substitute price rises - could push short trips to bike share.
- Problem: same month as Citi Bike's own Jan 2026 increases - entangled;
  system-wide. EXECUTED-DESCRIPTIVE anyway (run 22, e5_fare_study.py,
  results/e5_fare_2026_did.json): near-subway (250m) vs far (>500m)
  pct differential -1.87pp vs -2.06pp in the treated-baseline YoY window,
  diff +0.19pp; no inference intervals - a small descriptive estimate is
  not evidence of no effect.
  Entanglement with A16/A17 documented, not resolved.
- Source: https://www.mta.info/press-release/mta-board-adopts-fare-and-toll-increases-take-effect-january-2026

### E6 - G train 2026 weekend closures - MODERATE candidate (pending enumeration)
- What: 16 closure weekends in 2026 (9 on the Bedford-Nostrand-Court Sq
  segment) for continued signal work; documented Citi Bike surge and
  dock-full saturation in Greenpoint during closures.
- Dates: ENUMERATED (data/g_2026_weekends.json) from Wayback snapshots of
  https://www.mta.info/article/service-changes-g-line-2026 - 12 full-closure
  weekends Apr-Oct 2026 plus Nov partial-stop weekends and the Nov 27-30
  future weekend; December weekends planned then cancelled. ALL dates are
  PLANNED exposure until corroborated by positive actual evidence;
  absence of a cancellation notice is not corroboration. Coverage gap:
  no archived snapshot 2026-07-17 to 2026-08-31. Typical window
  9:30-9:45pm Fri to 5am Mon.
- Confounds: saturation CAPS observed ridership in treated areas during
  treatment (biases effects toward zero - must be stated, not projected
  from 2026 onto other years); shuttle buses; November windows are
  partial stop-skips, not full suspensions (different exposure).
- Source: https://nyc.streetsblog.org/2026/08/20/citi-bike-is-stranding-cyclists-in-greenpoint-during-g-train-shutdowns
- Status: dates enumerated (planned labels); corroboration of realized
  closures and 2026 station-day panels pending.

### E7 - Gasoline prices - NO DISCRETE EVENT VERIFIED YET (category preserved)
- The continuous retail price path is not itself a discrete shock and is
  excluded from event-study designs. The CATEGORY is preserved per Sam's
  brief: discrete fuel events may exist (NYS fuel-tax changes, supply
  shocks) and remain to be researched before any use. Continuous series
  (EIA weekly NY harbor/retail) could still serve as a covariate.

### E8 - Extreme weather (e.g. Feb 2026 snowfall 22.3") - CONTROL, not a treatment
- Discrete and dated, but affects the whole system and both groups; use as
  controls (NOAA daily Central Park) rather than as identification.

### E9 - Road closures - RESEARCH PENDING
- No specific 2024-2026 candidate verified yet (bridge/tunnel/street
  closures with mode-shift potential, e.g. BQE or bridge work). To be
  researched before inclusion.

### E10 - Other subway line closures 2024-2026 - RESEARCH PENDING
- L/F/J/M/A/C line works (e.g. any 2025-2026 segment shutdowns) to be
  enumerated from MTA service-change pages/news.


## Atomic expansion toward 50 candidates (Sam, 2026-11-25 16:01)

Sam asked for 50 DISTINCT meaningful candidate questions/events. Counting
rule (deduplicated, Main 16:19): one atomic candidate = one dated event or
one well-posed question with its own exposure window and comparison design.
A family entry that CONTAINS atomic events is a non-counted container: the
G-2026 family (E6) does not count on top of its weekends, and the price
family (E4) does not count on top of its dates. A family counts only through
its distinct atomic children (E1 counts as its three tested phases).

Status taxonomy (kept separate, never merged into one number):
- TESTED-REJECTED: design executed, diagnostics failed (associations only).
- CANDIDATE-CORROBORATED: dates from official/verified sources, design not
  yet run.
- CANDIDATE-PLANNED: dates from MTA planned-service publications; NOT
  execution-ready until the closure is corroborated as actually run.
- CANDIDATE-PROXY: exposure inferred from official MTA ridership data by
  our threshold detector; NOT confirmed by independent official service
  evidence. Low entries can have other causes (feed/payment gaps, gate
  closures, demand shocks); the >=2-station rule and the 15% threshold
  make a pure demand shock implausible (closed days read 1-61 entries vs
  thousands; holiday weekends dip only to 50-65% of median), but proxy
  stays proxy until an official source confirms segment and window.
- CANDIDATE-OFFICIAL: official MTA service evidence content-verified for
  the specific window and segment.
- RESEARCHED-REJECTED: researched and rejected with evidence (e.g. no
  exposure). Retained in the candidate count: rejection is a result.
- BLOCKED: real event, execution blocked on a named gap.
- UNRESEARCHED: queue slot, no verified date yet.

DEDUP LEDGER (unique candidate IDs; corrected 2026-11-25 18:10 - phases are NOT
summed as entries: E1 is ONE candidate. The earlier 50 counted E1's three phases
as three atomic children; the true-50 is restored by two new distinct sourced
candidates A51 and A52 below, not by phase counting. Rejected candidates retained
in the count - a documented rejection is completed research, not a deletion):
- E1 phases P1/P2/P3 (2024-06-28, 07-05, 08-12): 1, TESTED-REJECTED (three dated
  phase windows under one candidate ID).
- A1 G-2026 Apr 17-20: 1, CANDIDATE-OFFICIAL (MTA Weekender content
  verified) + proxy-detected.
- A2, A3, A5, A6, A7, A9 G-2026 weekends: 6, CANDIDATE-PROXY (press
  announcements support A2/A7/A9; official segment/window confirmation
  pending for all six).
- A20-A41 detected closure weekends 2024-2026: 22, CANDIDATE-PROXY.
- A4, A8, A10, A11, A12: 5, RESEARCHED-REJECTED (official ridership shows
  all G-only stations open at normal levels those weekends; high north
  entries rule out a full north closure but NOT southern F-shared-segment
  exposure, which this method cannot see - rejection is scoped to
  G-only-station exposure).
- A18-A19 G-2026 partial stop-skip weekends: 2, CANDIDATE-PLANNED + BLOCKED
  on 202611 tripdata publication.
- A13, A14 Citi Bike price dates: 2, EXECUTED-DESCRIPTIVE (run 23,
  price_diffstudy.py v1 extension, results/price_diffstudy_v1.json).
  A13 pre window is a single holiday-season month (2023-12) - noisy;
  no YoY references built yet (2022-12/2023-02..04 and 2023-05..09
  panels are the extension).
- A15-A17 Citi Bike price dates: 3, EXECUTED-DESCRIPTIVE
  (price_diffstudy.py, results/price_diffstudy_v1.json).
- E2 congestion pricing launch: 1, EXECUTED-DESCRIPTIVE (run 21,
  e2_congestion_study.py, results/e2_congestion_2025_did.json; A15
  same-week entanglement documented; pct-change differential primary).
- E5 subway fare hike: 1, EXECUTED-DESCRIPTIVE (run 22,
  e5_fare_study.py, results/e5_fare_2026_did.json; exact effective date
  2026-01-04 verified from MTA tariff + fares page; near-subway vs far
  differential +0.19pp vs the treated-baseline YoY window (no inference
  intervals; a small descriptive estimate is not evidence of no effect).
- E3 service-area expansion: 1, BLOCKED on per-station install dating.
Non-counted: E4/E6 containers; E7 (no discrete event); E8 (control, not a
treatment candidate); E9/E10 (queues); Nov 27-30 future window; December
cancellation (placebo, not a treatment).
Dedup notes: 2024 weekends inside E1 phase windows (Jul 6 - Aug 31
detections) ARE the E1 exposures, never separate candidates. No date
appears twice in the ledger (checked A20-A41 against E1/E6 windows).
Method limitations (detector): F-shared stretch south of Hoyt-Schermerhorn
invisible (counts are a floor); reroutes that keep stations open invisible;
our 2024 count (11) differs from NYCuriosity's published 12 - unresolved,
likely a threshold or scope difference; station IDs verified 10 complexes
(282,283,284,286-292; id 285 does not exist; Lorimer/Metropolitan is
L-shared and correctly excluded); identical IDs in both ridership datasets.
Endogeneity guard: treatment windows are defined ONLY from subway-side
data (MTA ridership, official pages), never from Citi Bike outcomes.
Exploratory proxy-window estimates may run but must be labeled
proxy-treatment, exploratory.

### Batch 1 (GROUNDED 2026-11-25): 14 G-2026 closure weekends (12 full + 2 partial) + 5 Citi Bike price dates = 19 atomic candidates

G-2026 weekend closures (source: data/g_2026_weekends.json, enumerated from
Wayback snapshots of https://www.mta.info/article/service-changes-g-line-2026
plus live page 2026-11-25; ALL are PLANNED exposure until corroborated by
positive actual evidence; Kaggle dock-availability covers only through
2026-09-27, so October windows need tripdata-only designs):

- A1 2026-04-17 to 04-20, full closure (segment not recorded in snapshot). EXECUTED (run 11, results/g_weekend_north_apr2026_did.json).
  Status: planned; corroboration pending. Feasible: tripdata Apr 2026 +
  station-day panel (202604 done).
  Detection: OFFICIAL + PROXY: MTA Weekender Apr 17-20 page content verified ("trains aren't running between Court Sq and Bedford-Nostrand Avs") AND ridership proxy detection 2026-04-18 (ridership detection 2026-04-18, all 6 north stations dark; MTA Weekender Apr 17-20 official page also confirms segment Court Sq to Bedford-Nostrand).
- A2 2026-05-29 to 06-01, Bedford-Nostrand Avs to Church Av. Status: EXECUTED (run 12, results/g_weekend_south_may2026_did.json).
  planned; corroboration pending. Feasible: 202605/202606 panels (done) +
  Kaggle 2026 availability.
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) (2026-05-30, south segment Classon/Clinton-Washington/Fulton dark = Bedford-Nostrand to Hoyt-Schermerhorn; PIX11 2026-05-28 contemporaneous).
- A3 2026-06-06 to 06-07, full closure. Status: planned (announced list). EXECUTED (run 13, results/g_weekend_north_jun6_2026_did.json).
  Feasible: 202606 panel + Kaggle.
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) but exposure differs from plan label: 2026-06-06 detection shows NORTH partial (5 stations, Court Sq to Nassau Av pattern), not a full closure. Use actual exposure, not the announced one.
- A4 2026-06-12 to 06-15, full closure. Status: planned (announced list).
  Feasible: 202606 panel + Kaggle.
  Detection: REJECTED-NO-EXPOSURE. Ridership at all ten G-only stations was normal on 2026-06-13/14 (e.g. Greenpoint Av ~7,000+ entries vs ~20 when actually closed). No station-closing exposure occurred on the G-only stretch this weekend; any work was on the F-shared southern stretch (invisible to this detector) or did not run. Not a usable treatment for Greenpoint exposure designs; retained as documentation, NOT counted.
- A5 2026-06-19 to 06-22, Court Sq to Bedford-Nostrand Avs. Status: EXECUTED (run 14, results/g_weekend_north_jun20_2026_did.json).
  planned. Feasible: 202606 panel + Kaggle.
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) (2026-06-20, all 6 north stations dark; MTA Weekender Jun 19-22 official).
- A6 2026-07-10 to 07-13, Court Sq to Bedford-Nostrand Avs. Status: EXECUTED (run 15, results/g_weekend_north_jul2026_did.json). Exposure OFFICIAL-CORROBORATED (N2, 2026-11-26).
  planned. Feasible: 202607 panel (done) + Kaggle.
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) (2026-07-11, all 6 north stations dark).
- A7 2026-09-11 to 09-14, Court Sq to Bedford-Nostrand Avs (per snapshot). EXECUTED (run 17, results/g_weekend_north_sep12_2026_did.json).
  Status: planned. Feasible: 202609 panel (TODO) + Kaggle (ends 09-27,
  covers window).
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) (2026-09-12, all 6 north stations dark; Greenpoint Av 21 entries vs ~5,700 median Saturday).
- A8 2026-09-18 to 09-21, full closure. Status: planned, LOW CONFIDENCE
  (fragment snapshot). Feasible: 202609 panel (TODO) + Kaggle (partially:
  window ends 09-21, within coverage).
  Detection: REJECTED-NO-EXPOSURE. Ridership at all ten G-only stations was normal on 2026-09-19/20 (e.g. Greenpoint Av ~7,000+ entries vs ~20 when actually closed). No station-closing exposure occurred on the G-only stretch this weekend; any work was on the F-shared southern stretch (invisible to this detector) or did not run. Not a usable treatment for Greenpoint exposure designs; retained as documentation, NOT counted.
- A9 2026-09-25 to 09-28, full closure. Status: planned. Feasibility EXECUTED (run 18, results/g_weekend_north_sep26_2026_did.json).
  LIMITED: Kaggle archive ends 09-27 mid-window; tripdata 202609 only.
  Detection: EXPOSURE PROXY (ridership-inferred, official service evidence still pending except where a verified official page is named) (2026-09-26, all 6 north stations dark; NYCuriosity Sep 21 article + MTA Weekender Sep 25-28).
- A10 2026-10-09 to 10-12, full closure. Status: planned. Tripdata only
  (202610 panel TODO); no availability data.
  Detection: REJECTED-NO-EXPOSURE. Ridership at all ten G-only stations was normal on 2026-10-10/11 (e.g. Greenpoint Av ~7,000+ entries vs ~20 when actually closed). No station-closing exposure occurred on the G-only stretch this weekend; any work was on the F-shared southern stretch (invisible to this detector) or did not run. Not a usable treatment for Greenpoint exposure designs; retained as documentation, NOT counted.
- A11 2026-10-16 to 10-19, full closure. Status: planned. Tripdata only.
  Detection: REJECTED-NO-EXPOSURE. Ridership at all ten G-only stations was normal on 2026-10-17/18 (e.g. Greenpoint Av ~7,000+ entries vs ~20 when actually closed). No station-closing exposure occurred on the G-only stretch this weekend; any work was on the F-shared southern stretch (invisible to this detector) or did not run. Not a usable treatment for Greenpoint exposure designs; retained as documentation, NOT counted.
- A12 2026-10-23 to 10-26, full closure. Status: planned. Tripdata only.
  Detection: REJECTED-NO-EXPOSURE. Ridership at all ten G-only stations was normal on 2026-10-24/25 (e.g. Greenpoint Av ~7,000+ entries vs ~20 when actually closed). No station-closing exposure occurred on the G-only stretch this weekend; any work was on the F-shared southern stretch (invisible to this detector) or did not run. Not a usable treatment for Greenpoint exposure designs; retained as documentation, NOT counted.
- A18 2026-11-13 to 11-16, PARTIAL exposure (Church Av-bound trains skip
  4 Av-9 St, 15 St-Prospect Park, Fort Hamilton Pkwy). Status: planned.
  Counted per Main 16:20 (partial exposures are a valid class; design must
  use stop-level exposure, not segment closure). DATA BLOCKED: 202611
  tripdata not yet published (NoSuchKey 2026-11-25).
- A19 2026-11-20 to 11-23, PARTIAL exposure (same skip pattern both
  directions per live page). Status: planned. Same 202611 data block.
Excluded from atomic count: Nov 27-30 future window (not yet exposable),
December weekends (cancelled - usable as a placebo/cancellation check,
not a treatment).

Citi Bike price events (source: docs/price-usage-design.md; system-wide, so
each is a differential-exposure design, not a clean event study):

- A13 2024-01-04 price increase. Differentials: member vs casual, ebike vs
  classic, NJ. EXECUTED-DESCRIPTIVE (results/price_diffstudy_v1.json):
  member e-bike share +3.5pp raw (pre = single month 2023-12, holiday
  season - noisy, flagged).
- A14 2024-07-10 price increase (lands INSIDE E1 Phase 2 window -
  entanglement must be modeled, not ignored). EXECUTED-DESCRIPTIVE
  (results/price_diffstudy_v1.json): member e-bike share +1.5pp raw.
- A15 2025-01-06 price increase (one day after congestion pricing E2 -
  entangled; flagged in the study output). EXECUTED-DESCRIPTIVE
  (results/price_diffstudy_v1.json).
- A16 2026-01-05 price increase (same month as subway fare E5).
  EXECUTED-DESCRIPTIVE (results/price_diffstudy_v1.json).
- A17 2026-01-28 annual membership fee increase. EXECUTED-DESCRIPTIVE,
  combined Jan-2026 window only - member_casual is ride-time status, not
  plan identity, so the annual-fee margin is not separately identifiable
  from the 2026-01-05 rate change.

### Batch 2 (GROUNDED 2026-11-25, closures detected in official MTA ridership - proxy grade): 22 additional G closure weekends 2024-2026

Source: our own detection pipeline (src/nyc_atlas/g_closure_detection.py,
results/g_closure_detection.json) over MTA Subway Hourly Ridership
(data.ny.gov wujg-7c2s for 2024, 5wq4-mkjj for 2025-2026), replicating
NYCuriosity's published method: a G-only station-day is closed when entries
fall below 15% of its same-weekday same-year median; a closure weekend has
>=2 closed stations. Method validation: our Jan-Aug 2026 count is exactly
15 of the first 34 weekends, matching NYCuriosity's published count.
These are PROXY exposures (ridership-inferred), one grade above
CANDIDATE-PLANNED but below CANDIDATE-OFFICIAL: each still needs
independent official segment/window confirmation. All are CANDIDATE-PROXY. Data feasibility: 2024
windows have panels (202405-202410); 2026 windows have panels
(202604-202610); 2025 windows need new station-day pulls (tripdata zips
exist, compute only).

2024 (pre-E1 weekends, north segment):
- A20 2024-05-04 weekend (Court Sq to Bedford-Nostrand, 6 stations). EXECUTED (run 8, results/g_weekend_north_mayjun2024_did.json).
- A21 2024-06-08 weekend (Court Sq to Bedford-Nostrand, 6 stations). EXECUTED (run 8, results/g_weekend_north_mayjun2024_did.json).

2025 (10 weekends):
- A22 2025-02-15 (Bedford-Nostrand to Hoyt-Schermerhorn, 3 south). EXECUTED (run 3: clintonhill_febmar2025, results/g_weekend_clintonhill_febmar2025_did.json).
- A23 2025-03-29 (south, 3). EXECUTED (run 3, same file; pooled with A22).
- A24 2025-06-14 (partial north, 2). EXECUTED (run 7: north_jun2025_partial, results/g_weekend_north_jun2025_partial_did.json; window Jun 1 - Jul 20 to keep the Jul 26+ closures out of the placebo pool; 7 treated: 21 St x4, Greenpoint x3). Contrast +0.201 (SE 0.062), CI95 [+0.081, +0.322] - POSITIVE, rides UP ~22% on the closure weekend vs ordinary weekends; placebo -0.072 (CI includes zero). Single weekend, proxy-treatment, exploratory; partial-closure substitution hypothesis (bike replaces the truncated northern trip) is a label, not an established mechanism.
- A25 2025-07-26 (north, 6). EXECUTED (run 1: north_julaug2025, results/g_weekend_north_julaug2025_did.json; 4 weekends pooled).
- A26 2025-08-02 (north, 6). EXECUTED (run 1: north_julaug2025, results/g_weekend_north_julaug2025_did.json; 4 weekends pooled).
- A27 2025-08-09 (north, 6). EXECUTED (run 1: north_julaug2025, results/g_weekend_north_julaug2025_did.json; 4 weekends pooled).
- A28 2025-08-16 (north, 6). EXECUTED (run 1: north_julaug2025, results/g_weekend_north_julaug2025_did.json; 4 weekends pooled).
- A29 2025-10-11 (north, 6). EXECUTED (run 2: north_oct2025, results/g_weekend_north_oct2025_did.json).
- A30 2025-12-13 (north, 6). EXECUTED (run 4: north_dec2025, results/g_weekend_north_dec2025_did.json; pooled with A31).
- A31 2025-12-20 (north, 6). EXECUTED (run 4, same file).

2026 (8 weekends NOT in the MTA planned list we had enumerated - the
Jan-Mar closures were never in our registry, and Aug 8/22 fall in the
Wayback snapshot gap):
- A32 2026-01-03 (south, 3). EXECUTED (run 9, results/g_weekend_south_jan2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A33 2026-01-10 (south, 3). EXECUTED (run 9, results/g_weekend_south_jan2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A34 2026-01-17 (south, 3). EXECUTED (run 9, results/g_weekend_south_jan2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A35 2026-02-28 (north, 6). EXECUTED (run 10, results/g_weekend_north_febmar2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A36 2026-03-07 (north, 6). EXECUTED (run 10, results/g_weekend_north_febmar2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A37 2026-03-14 (north, 6). EXECUTED (run 10, results/g_weekend_north_febmar2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A38 2026-03-21 (north, 6). EXECUTED (run 10, results/g_weekend_north_febmar2026_did.json). Exposure OFFICIAL-CORROBORATED (N2).
- A39 2026-03-28 (north, 6). EXECUTED (run 10, results/g_weekend_north_febmar2026_did.json). (A35-A39 = the five consecutive Feb/Mar weekends.) Exposure OFFICIAL-CORROBORATED (N2).
  weekends NYCuriosity reported.)
- A40 2026-08-08 (north, 6). EXECUTED (run 16, results/g_weekend_north_aug2026_did.json).
- A41 2026-08-22 (north, 6). EXECUTED (run 16, results/g_weekend_north_aug2026_did.json).

Concentration note: north-segment closures are the Greenpoint-relevant
exposures; south-segment closures (Classon/Clinton-Washington/Fulton) are
a different treated geography. Choose per design, do not pool blindly.

### Model-run accounting (2026-11-25)

### Proxy-exposure corroboration (2026-11-26, handoff N2 - headline exposures DONE)

Official contemporaneous MTA Weekender notices corroborate the three
headline exposures weekend-by-weekend (fetched 2026-11-26):

- A32/A33/A34 (run 9, south_jan2026; detector days 2026-01-03/04,
  01-10/11, 01-17/18): G "trains aren't running between Bedford-Nostrand
  Avs and Church Av" (signal modernization) in
  mta.info/article/mta-weekender-january-2-5-2026,
  mta-weekender-january-9-12-2026, and
  mta-weekender-martin-luther-king-jr-day-weekend-2026. All 3 detector
  weekends match official notices on the south segment.
- A35-A39 (run 10, north_febmar2026; detector days 2026-02-28/03-01,
  03-07/08, 03-14/15, 03-21/22, 03-28/29): G "trains aren't running
  between Court Sq and Bedford-Nostrand Avs" in
  mta-weekender-february-27-march-2-2026, mta-weekender-march-6-9-2026,
  mta-weekender-march-13-16-2026, mta-weekender-march-20-23-2026,
  mta-weekender-march-27-30-2026. All 5 detector weekends match, exact
  north segment; reasons given: signal modernization (Mar 27-30 says
  track maintenance).
- A6 (run 15, north_jul2026; detector days 2026-07-11/12):
  mta-weekender-july-10-13-2026 lists G Court Sq to Bedford-Nostrand
  Avs, 9:45pm Fri-5am Mon, signal modernization, T403 shuttle buses.
  ABC7 2026-05-31 reported the MTA rescheduled this work from the
  June 12 weekend to the July 10 weekend (per Assemblymember
  Gallagher), consistent with the enumeration snapshot 20260710061108.

Grade change: A6, A32-A39 exposures are now OFFICIAL-CORROBORATED
(contemporaneous official notices per detector weekend). This upgrades
the EXPOSURE only. The estimates remain associations: the contrast was
chosen after model review and cross-event dependence is not fully
modeled; no causal claim is added by corroboration.

Scope decision (per Main 2026-11-26): all remaining CANDIDATE-PROXY
exposures (A2, A3, A5, A7, A9, A20-A31, A40, A41) keep the proxy label
PERMANENTLY in every final table rather than expanding source passes.

### Cross-event synthesis (2026-11-26, handoff N3 - COMPLETE)

src/nyc_atlas/closure_synthesis.py (offline, reads saved run JSONs only,
no reruns) -> results/closure_synthesis_2026-11-26.json; 12 new tests,
suite 88/88. 19 result files = 16 unique primary events + 1 duplicate
(g_weekend_2025_north_did.json = julaug2025, excluded) + 2 snsens
variants (excluded from primary pools). Comparability tiers fixed BEFORE
pooling: geography (north/south/clintonhill) x intensity (full/partial).

- north full-closure pool (k=12): fixed-effect +0.113 log1p (se 0.020,
  ~+12.0%), Cochran's Q p=0.33 (I2=0.12 - homogeneity not rejected,
  which is NOT proof of a common causal effect); random-effects DL
  +0.112, 95% prediction interval [+0.042, +0.183];
  non-overlapping-window subset (k=6) +0.140 (se 0.026), consistent.
  Sign 10/12 positive, exact p=0.039. Pooled SEs combine per-run
  within-run station-clustered SEs by inverse variance under a
  cross-event independence assumption - NOT cluster-robust across
  events; the subset check removes window overlap only, not station or
  serial dependence. All pooled reads are ASSOCIATIONS with
  proxy-treatment exposures and a post-hoc contrast, not established
  closure causal effects.
- ORDINARY-WEEKEND BASELINE ADJUSTMENT (not a pretrend test): pooled
  ordinary-weekend coefficient north +0.069 (se 0.022, CI excludes
  zero) - in the observed comparison windows treated stations show a
  higher ordinary-weekend level; the design-corrected contrast
  subtracts it. No leads/pre-period test was run, so no
  parallel-trends claim. No single event's CI excluded zero; the
  pooled one does.
- south (k=2): comparability FAILS (Q p=0.008, I2=0.86): south_jan2026
  +0.481 vs south_may2026 -0.534. NOT pooled; reported as two distinct
  events. Both south placebos individually nonzero (opposite signs).
- clintonhill (k=1) and north_jun2025_partial (k=1, partial intensity):
  standalone, no pooling.
- Multiplicity: Holm across all 16 primary contrasts; survivors at
  0.05: south_jan2026, north_jul2026, north_jun2025_partial.
- ARTIFACT DEFECT DISCLOSED (not silently fixed; artifacts frozen):
  11 of the 19 result files carry a stale prose `design` block copied
  from the julaug2025 run (describes 2025 weekends while numeric
  window/closure_days are 2024/2026): 10 of the 16 primary events plus
  1 of the 2 sensitivity variants (north_febmar2026_snsens). Numeric
  fields verified per-file correct; the prose is wrong. Flagged
  per-file in the synthesis output's artifact_notes; anyone reading a
  run JSON must rely on its numeric fields, not the prose design
  block. This flag stays visible in the final report.

What the collection shows: a consistent positive closure-weekend
ASSOCIATION at north-segment stations (~+11 to +12% rides, stable
across 12 events and the window-overlap subset), AFTER removing a
higher ordinary-weekend level observed at the same stations (a baseline adjustment, not a pretrend test). What it does NOT
establish: a causal closure effect (proxy exposures, post-hoc
contrast, cross-event dependence not fully modeled); anything about
the south segment as a class (two events disagree in sign); anything
pre-declared (contrast chosen after model review); official
confirmation of the proxy exposures (N2 pending).

18 model runs + 1 descriptive execution cover 32 registry entries (runs 8-18 added 2026-11-25 17:23): run 1 north_julaug2025 (A25-A28
pooled), run 2 north_oct2025 (A29), run 3 clintonhill_febmar2025 (A22+A23
pooled), run 4 north_dec2025 (A30+A31 pooled; contrast -0.095, SE 0.298,
CI95 [-0.679, +0.490], very imprecise), run 5 congestion_pause_2024 (A48;
pretrend diagnostic FAILED - keep any no-effect claim out), run 6
path_hoboken_2025 (A49; large terminal-station drop, clean pretrends, tiny
cohort), run 7 north_jun2025_partial (A24; positive contrast, single weekend).
A50 executed-descriptive. All 10 detected 2025 weekends now executed.
Runs 8-18 (2026-11-25, queue execution batch; all proxy-treatment,
exploratory, contrasts design-corrected; stop sets and dates ONLY from
results/g_closure_detection.json - planned full closures A1/A3/A9 read as
north-segment in ridership, so detector lists are the treatment source of
truth; windows exclude every other detected closure weekend; all cohorts PRIMARY = full sample, no dropped
days; weather variants are SENSITIVITIES chosen after review, dropping
every IEM SN-presence-flag day in the window (weather_knyc_daily_2026
.json) - a symmetric source-code criterion, never an outcome threshold,
and no SN-flag day is asserted to suppress riding beyond the A50
descriptive evidence; the snsens variant of south_jan2026 drops A34's
closure weekend (Jan 17/18 both SN-flagged), so it covers A32+A33 only;
north_mayjun2024 uses the full April 2024 pre-period (202404 panel
built 2026-11-25; May-start truncation recorded as sensitivity only).
MULTIPLICITY: 18 runs x 2+ radii/spec variants across the project are
many exploratory comparisons over few treated clusters with proxy
exposures; CIs are unadjusted and positive results need joint pretrend
tests before any causal reading - none claimed here):
- run 8 north_mayjun2024 (A20+A21): contrast +0.060 (SE 0.180), CI95 [-0.293, +0.413]; weekend placebo +0.120 [-0.009, +0.249] borderline. Sensitivity: May-start window (before 202404 panel was built) gave +0.029 [-0.327, +0.385], placebo +0.150 [+0.011, +0.289] - same imprecise near-zero read. results/g_weekend_north_mayjun2024_did.json
- run 9 south_jan2026 (A32-A34): PRIMARY full sample, no dropped days: contrast +0.481 (SE 0.104), CI95 [+0.276, +0.685]; placebo -0.135 [-0.263, -0.008]. SN-flag sensitivity (south_jan2026_snsens): +0.486 [+0.280, +0.692], placebo -0.089 [-0.204, +0.025] - robust. results/g_weekend_south_jan2026_did.json
- run 10 north_febmar2026 (A35-A39): PRIMARY full sample, no dropped days: contrast +0.235 (SE 0.096), CI95 [+0.048, +0.423]; placebo +0.008 [-0.159, +0.176]. SN-flag sensitivity (north_febmar2026_snsens): +0.211 [-0.025, +0.447], placebo +0.012 [-0.192, +0.216] - point estimate stable, interval widens. results/g_weekend_north_febmar2026_did.json
- run 11 north_apr2026 (A1): contrast +0.182 (SE 0.104), CI95 [-0.022, +0.386]; placebo +0.087 [-0.047, +0.220]. results/g_weekend_north_apr2026_did.json
- run 12 south_may2026 (A2): contrast -0.534 (SE 0.369), CI95 [-1.257, +0.189], very imprecise; placebo +0.162 [+0.072, +0.252] nonzero. results/g_weekend_south_may2026_did.json
- run 13 north_jun6_2026 (A3): contrast +0.077 (SE 0.152), CI95 [-0.222, +0.375]; placebo +0.038 [-0.104, +0.179]. results/g_weekend_north_jun6_2026_did.json
- run 14 north_jun20_2026 (A5): contrast +0.275 (SE 0.236), CI95 [-0.189, +0.739]; placebo -0.009 [-0.199, +0.181]. results/g_weekend_north_jun20_2026_did.json
- run 15 north_jul2026 (A6): contrast +0.188 (SE 0.039), CI95 [+0.112, +0.265]; placebo +0.110 [-0.033, +0.253]. results/g_weekend_north_jul2026_did.json
- run 16 north_aug2026 (A40+A41): contrast +0.054 (SE 0.041), CI95 [-0.027, +0.134]; placebo +0.107 [-0.042, +0.256]. results/g_weekend_north_aug2026_did.json
- run 17 north_sep12_2026 (A7): contrast +0.106 (SE 0.065), CI95 [-0.022, +0.233]; placebo +0.027 [-0.110, +0.164]. results/g_weekend_north_sep12_2026_did.json
- run 18 north_sep26_2026 (A9): contrast +0.103 (SE 0.068), CI95 [-0.032, +0.237]; placebo +0.058 [-0.095, +0.211]. results/g_weekend_north_sep26_2026_did.json
 All weekend runs:
proxy-treatment, exploratory; contrasts design-corrected after initial model
review, not pre-declared. first_active audit 2026-11-25: min-across-months
verified in classification and weekend-study loaders; only the new pause
script had the overwrite bug, fixed before results - no earlier outputs
change.

### Slots 48-50 (A48-A50 added 2026-11-25 17:05; A51-A52 added 18:10, grounding verified)

- A51 (Q-TRANSIT) F/M route swap effective 2025-12-08 - EXECUTED-DESCRIPTIVE
  (run 20, src/nyc_atlas/fm_swap_study.py, results/fm_swap_2025_did.json).
  Eight affected stops grounded from mta.info/article/f-m-swap + MTA press
  release; stop coordinates from data.ny.gov MTA Subway Stations (GTFS
  values). Weekday-only design (swap applies ~6a-9:30p weekdays), 250m
  mapping, 100-station control box, holiday sensitivity cut, weekly
  pretrend table, independent recomputation check passed. Headline: no
  material differential at 53 St-line stations (DiD +0.07 rides/day/
  station); small positive at 63 St-line stations (+4.1).
- A52 (Q-POLICY) Member e-bike fare cap announced 2026-11-23 - CANDIDATE-
  CORROBORATED, PROSPECTIVE (nyc.gov press release + transcript: member e-bike
  per-minute fares capped at $3.65, prices frozen through 2029, cap effective
  2027). Future-effective: NOT testable now; blocked on post-effective tripdata.
  Counts as a sourced candidate; must never be reported as a completed study.

- A48 (Q-POLICY) Congestion-pricing PAUSE announced 2024-06-05 -
  CANDIDATE-CORROBORATED (governor.ny.gov transcript dated June 5, 2024).
  Distinct from E2 (program start 2025-01-05). EXECUTED 2026-11-25 (run 5,
  results/congestion_pause_2024_did.json): CBD (769 stations south of 60th
  St) vs 1,335 others, station+date FE. Estimate -0.007 (SE 0.020), CI95
  [-0.046, +0.032] - tight null, consistent with an expectations-only event.
  DIAGNOSTIC FAILED: pretrend placebo (fake 2024-05-15 event, pre rows) -0.098
  (SE 0.018), CI95 [-0.134, -0.062] - CBD stations drift down vs non-CBD
  within May, so parallel trends do not hold for this split and the null is
  not a validated causal read. Reported as executed-with-failed-diagnostic.
- A49 (Q-TRANSIT) PATH Hoboken Terminal full closure 2025-01-30 23:59 to
  2025-02-25 05:00 - CANDIDATE-CORROBORATED (panynj.gov press release +
  hobokennj.gov advisory). EXECUTED 2026-11-25 (run 6,
  results/path_hoboken_2025_did_r250.json + _r500.json). Earlier "blocked -
  no NJ stations" claim was WRONG: NYC monthly files lack NJ, but separate
  JC-YYYYMM-citibike-tripdata files exist in the same bucket (found via S3
  XML listing after the .zip-only probe 404'd; JC files use .csv.zip suffix).
  JC panels built (station_day_jc202501..03, 83-85 stations).
  r250 (2 terminal stations): closure -1.029 (SE 0.030), CI95
  [-1.087, -0.971], approx -64% departures at the two Hoboken Terminal
  stations during closure; reopen -0.094 (SE 0.053), CI95 [-0.198, +0.011];
  pretrend fake-closure +0.013 (SE 0.070), CI95 [-0.124, +0.150] - clean.
  r500 (5 stations): closure -0.534 (SE 0.191), CI95 [-0.908, -0.161];
  pretrend -0.033 (SE 0.066) - clean. Direction: demand loss at terminal
  stations without PATH arrivals, consistent with fewer inbound commuters.
  DOCK/BIKE SUPPLY DURING CLOSURE - GENERALLY AVAILABLE, NOT PROVEN
  UNCONSTRAINED (results/hoboken_terminal_supply_windows.json, from Kaggle
  citi_bike_stations_2025.parquet, 593.5M rows, Jan 1 - Dec 31 2025 span):
  both terminal stations polled continuously all 25 closure days (18,150
  polls each, zero closure-window gaps >10min; full-2025 QC: Hudson 20
  gaps >10min max 3h, River none). Hudson: installed/renting/returning
  1.0 in all windows; avg bikes 13.2 pre / 10.4 closure / 10.6 post;
  empty-poll share 8.9% / 0.7% / 24.3%; dock-full share 16.4% / 3.3% /
  13.4%. River: renting 100% / 96.3% / 99.9%; avg bikes 14.9 / 12.1 /
  13.2; empty share 19.5% / 7.3% / 24.7% (closure worst hour 19:00 at
  17.7%); dock-full 27.2% / 27.6% / 28.9%. Bikes and docks were if
  anything MORE available during closure than pre/post (lower demand),
  but River St shows short not-renting periods and evening empty spikes,
  so supply constraint is not fully excluded and the confound is NOT
  claimed removed. FEW-TREATED INFERENCE
  (results/path_hoboken_2025_inference_r250.json): 400 empirical placebo
  reassignments of treated status to random eligible JC station pairs;
  none reached the actual -1.029 (null mean +0.034, sd 0.107, range
  [-0.335, +0.350]); Monte Carlo two-sided p = (0+1)/(400+1) ~ 0.0025.
  This is an empirical placebo rank, not a randomized causal test - its
  validity depends on exchangeability of pseudo pairs with the terminal
  pair, which random sampling does not guarantee. Joint pretrend Wald on
  treated x January-week dummies: chi2 93.4 (df 5) - the pre-period
  treated-control gap wobbles 1.39-1.59 by week, so parallel trends do
  not hold exactly at this precision (the closure drop to 0.38-0.51 is
  ~5-10x the wobble); the Wald test itself is fragile with 2 treated
  clusters. Labels: exploratory, tiny treated cohort (2-5 stations),
  official-window corroborated, supply checked (generally available, not
  proven unconstrained), promising association with strong localization
  evidence - NOT a causal finding.
- A50 (Q-WEATHER) Feb 2026 blizzard - EXECUTED-DESCRIPTIVE 2026-11-25
  (results/blizzard_2026_descriptive.json). Official dating corroborated
  BEFORE execution: nyc.gov state-of-emergency release dated 2026-02-22
  (non-essential vehicles off streets 9pm Feb 22 - noon Feb 23); NBC storm
  totals published 2026-02-24. Systemwide rides on IEM SN-flag days vs
  weekday-matched non-snow days Feb 1 - Mar 15 2026: storm-window days
  Feb 22 ratio 0.356, Feb 23 ZERO rides. DATA ANOMALY: zero stations carry
  any 2026-02-23 record - consistent with a full system shutdown during the
  emergency but NOT independently verified; not reported as a behavioral
  100% drop. Non-storm SN days range 0.246-1.121 - presence-proxy wx codes
  include non-disruptive snow (Mar 1/12 ratios >= 1). Descriptive, citywide,
  no untreated group, no causal claim.

NOT added after review: cancelled-Dec-2026 closure (already adjudicated
non-counted: placebo, not a treatment; also future-window time-blocked);
station-opening cohort (would double-count E3's blocked install dating;
first_active is first observed ride, not a verified install date).

### Ledger status matrix (corrected 2026-11-25 18:10; counts are UNIQUE CANDIDATE IDs,
E1 counted once, not as three phases; model runs counted separately)

- TESTED-REJECTED - 1 entry: E1 (three dated phase windows under one
  candidate ID; comparison invalid on all three).
- EXECUTED - 40 entries: A22+A23 (run 3, results/g_weekend_clintonhill_febmar2025_did.json);
  A24 (run 7, results/g_weekend_north_jun2025_partial_did.json); A25-A28
  (run 1, results/g_weekend_north_julaug2025_did.json); A29 (run 2,
  results/g_weekend_north_oct2025_did.json); A30+A31 (run 4,
  results/g_weekend_north_dec2025_did.json); A48 (run 5,
  results/congestion_pause_2024_did.json, pretrend diagnostic FAILED);
  A49 (run 6, results/path_hoboken_2025_did_r250.json + _r500.json +
  path_hoboken_2025_inference_r250.json); A50 (descriptive,
  results/blizzard_2026_descriptive.json); runs 8-18 cover A20, A21,
  A32-A41, A1, A2, A3, A5, A6, A7, A9 (19 entries, see Model-run
  accounting). 18 model runs + 1 descriptive + the E1 pilot runs +
  A15-A17 price differentials (run 19, descriptive,
  src/nyc_atlas/price_diffstudy.py, results/price_diffstudy_v1.json); A51
  F/M swap (run 20, descriptive, src/nyc_atlas/fm_swap_study.py,
  results/fm_swap_2025_did.json); E2 congestion launch (run 21,
  descriptive, src/nyc_atlas/e2_congestion_study.py,
  results/e2_congestion_2025_did.json); E5 fare hike (run 22,
  descriptive, src/nyc_atlas/e5_fare_study.py,
  results/e5_fare_2026_did.json); A13+A14 price differentials (run 23,
  descriptive, price_diffstudy.py v1 extension after the 2023-12..
  2024-08 panel build, results/price_diffstudy_v1.json).
- RESEARCHED-REJECTED - 5 entries: A4, A8, A10, A11, A12 (official MTA
  ridership shows all G-only stations open at normal levels those weekends;
  rejection scoped to G-only-station exposure - southern F-shared-segment
  exposure is invisible to this method). Proof: detector output
  results/g_closure_detection.json + ridership audit notes in Batch 1.
- BLOCKED - 3 entries: A18, A19 (202611 tripdata not published, NoSuchKey;
  no alternative historical source - Kaggle GBFS archive ends 2026-09-27);
  E3 (per-station install dating unavailable; first_active is first
  observed ride, not install date).
- QUEUED DATA-PREP - 0 entries. All 50 unique candidate IDs adjudicated:
  40 executed + 1 tested-rejected (41 explored), 5 researched-rejected,
  3 externally blocked, 1 prospective. Extensions available: A13/A14 YoY
  references (2022-12/2023-02..04, 2023-05..09 from the annual zips).
- PROSPECTIVE - 1 entry: A52 (member e-bike fare cap announced 2026-11-23,
  effective 2027; blocked on post-effective tripdata - never report as a
  completed study).
- Total: 1 + 40 + 5 + 3 + 0 + 1 = 50 unique candidate IDs. Explored =
  TESTED-REJECTED + EXECUTED = 41. "50" means researched/adjudicated
  candidates; all feasible executions are done, extensions optional.

### Remaining research queues (reference; 50/50 reached)

- Q-TRANSIT (from E10, target 8-12): other MTA line segment closures
  2024-2026 (L, F, J/M, A/C, 7, N/R) + PATH Hoboken closure Jan-Feb 2025.
  Source: MTA service-change pages, press releases, Wayback where needed.
- Q-ROAD (from E9, target 3-5): bridge/tunnel/street closures with
  mode-shift potential (BQE work, bridge bike-path closures, major Open
  Streets conversions).
- Q-WEATHER (from E8, target 4-6): specific 2024-2026 dated storms/heat
  events as availability/demand instruments or controls (Feb 2026 blizzard
  already documented; enumerate others from NOAA/IEM records we hold).
- Q-POLICY (target 5-8): congestion pricing pause (Jun 2024) and revival
  (Nov 2024) as separate events; OMNY full rollout (Dec 2025, MetroCard
  retirement); Sammy's Law speed-limit change; ferry fare/service changes;
  e-bike/battery regulation dates; delivery-pay rules.
- Q-SYSTEM (target 2-4): Citi Bike system outages, OMNY outages, major
  unplanned subway disruptions with dated windows.

### Milestones

- M1 (DONE 2026-11-25): batch 1 written; deduplicated ledger = 47/50 after Main reconciliation: batch 2 added 22 proxy-detected closures and the 5 rejected planned windows stay in the count as researched-rejected
  (3 tested-rejected, 1 candidate-official, 28 candidate-proxy,
  5 researched-rejected, 7 candidate-corroborated, 2 candidate-planned,
  1 blocked).
- M1b: official-source date verification for every A1-A12 weekend (each
  keeps a corroboration checkbox; A8 low-confidence fragment needs an
  official MTA source or demotion).
- M2: Q-TRANSIT enumeration with official MTA sources.
- M3: Q-ROAD + Q-WEATHER + Q-POLICY + Q-SYSTEM batches (3 slots to 50; pick the strongest, not filler).
- M4: feasibility classification (data windows, corroboration status,
  comparison-group availability) for all 50.
- M5: execute feasible designs in batches; hard blockers documented, not
  papered over. Enumeration is not execution: Sam's ask is "do them all",
  so every candidate ends in results or a documented hard blocker.

## What the data cannot do (applies to every entry)

- No rider IDs: no individual switching, no rider-level panel.
- No trip GPS: mileage unobservable; straight-line distance proxy and
  duration only, always labeled as proxies.
- Availability (dock empty/full) was previously unobserved; the Kaggle
  GBFS archive (docs/kaggle-data-manifest.md) now provides 2-minute
  station-level availability for 2024 and 2026-01-01 to 2026-09-27.
  Saturation is measurable inside those windows; outside them (Oct-Dec
  2026, all 2025) it remains a stated bias.
- Monthly operating reports give total fleet only, not e-bike/classic mix.
