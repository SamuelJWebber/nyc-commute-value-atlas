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

## Rating scale

- STRONG: sharp date/time, clear exposed group, credible comparison group
  in the same data, plausibly exogenous timing.
- MODERATE: real discrete event but anticipation, simultaneity or
  comparison-group problems need explicit handling.
- WEAK: system-wide or entangled with another shock; usable only as a
  covariate or with a differential-intensity design.

## Registry

### E1 - G train summer 2024 shutdown - STRONG - CHOSEN PILOT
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
- Status: pilot in progress (station-day panels being built).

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

### E3 - Citi Bike service-area expansion - MODERATE/STRONG (supply side)
- What: 250+ new stations, 2,900 bikes (~half ebike), Bronx (Norwood,
  Riverdale), Brooklyn (Brownsville, East New York, Kensington, Bay Ridge),
  Queens (west of Flushing Meadows), plus infill docks in busy areas.
- Dates: announced 2024-12-13; installations BEGIN fall 2025; per-station
  go-live dates are recoverable from tripdata itself (first day a station
  appears = first_active in the station-day panels).
- Geography/mechanism: access shock - new docks make riding possible where
  it was not; also adds supply (bikes), which is a treatment in itself.
- Comparison: similar neighborhoods without new stations (propensity-style
  matching on baseline density); phased roll-out gives staggered timing.
- Confounds: site selection is not random (demand-driven targeting - the
  core endogeneity to discuss); simultaneous fleet-size changes.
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

### E5 - Subway/bus base fare $2.90 -> $3.00 - WEAK standalone
- What/date: MTA Board approved 2025-09-30; takes effect January 2026 with
  the full OMNY rollout (exact January date to pin down before use).
- Mechanism: substitute price rises - could push short trips to bike share.
- Problem: same month as Citi Bike's own Jan 2026 increases - entangled;
  system-wide. Use as covariate/context, not as its own event study.
- Source: https://www.mta.info/press-release/mta-board-adopts-fare-and-toll-increases-take-effect-january-2026

### E6 - G train 2026 weekend closures - MODERATE (pending enumeration)
- What: 16 closure weekends in 2026 (9 on the Bedford-Nostrand-Court Sq
  segment) for continued signal work; documented Citi Bike surge and
  dock-full saturation in Greenpoint during closures.
- Dates: NOT yet enumerated - MTA's 2026 G page carries only the current
  month; needs Wayback snapshots of
  https://www.mta.info/article/service-changes-g-line-2026 or per-weekend
  press releases.
- Confounds: saturation CAPS observed ridership in treated areas during
  treatment (biases effects toward zero - must be stated, not projected
  from 2026 onto other years); shuttle buses.
- Source: https://nyc.streetsblog.org/2026/08/20/citi-bike-is-stranding-cyclists-in-greenpoint-during-g-train-shutdowns
- Status: counts verified; date enumeration pending.

### E7 - Gasoline prices - NOT AN EVENT
- Continuous price path, not a discrete shock; excluded from event-study
  designs. Possible covariate (EIA weekly NY harbor/retail series) if a
  model needs substitute-price controls.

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

## What the data cannot do (applies to every entry)

- No rider IDs: no individual switching, no rider-level panel.
- No trip GPS: mileage unobservable; straight-line distance proxy and
  duration only, always labeled as proxies.
- Availability (dock empty/full) is not observed historically; saturation
  during treated periods caps measurable ridership.
- Monthly operating reports give total fleet only, not e-bike/classic mix.
