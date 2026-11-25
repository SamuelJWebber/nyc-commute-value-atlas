# Price increases vs usage: v1 results (descriptive YoY event study)

Bottom line: across 17 months of published tripdata, there is NO observed
aggregate shift from e-bikes to classic bikes after the January 2026 price
increase - the e-bike share of member-classified rides kept rising, as it had
before the increase. The analysis CANNOT isolate price effects: prices apply
system-wide (no untreated comparison group), weather and fleet supply moved
sharply over the same months, and tripdata has no rider IDs.

Design: docs/price-usage-design.md. Data: results/price_usage_v1.json
(built by src/nyc_atlas/bike_price_usage.py from one aggregate JSON per
month). Everything below is descriptive association, not causal evidence.

## Window and method

- Months: Sep-Dec 2024, Jan-Apr 2025, Sep-Dec 2025, Jan-Apr 2026, plus
  Oct 2026 (already aggregated). One published monthly tripdata zip per
  month (s3.amazonaws.com/tripdata/YYYYMM-citibike-tripdata.zip), streamed
  and deduplicated by ride_id.
- Comparisons are same-calendar-month, year over year. Pre-event baseline:
  Sep-Dec (2024 -> 2025). Post-event headline: Feb-Apr (2025 -> 2026).
  January 2026 is a fractional-treatment transition month (new per-minute
  rates from Jan 5, annual fee from Jan 28) and is excluded from both
  averages, reported alone.
- Verified price events and sources are in the design doc: member e-bike
  per-minute rate $0.17 (2023) -> $0.20 (Jan 2024) -> $0.24 (Jul 2024)
  -> $0.25 (Jan 2025) -> $0.27 (Jan 2026); annual membership $219.99 ->
  $239 on Jan 28, 2026.

## Findings

1. No aggregate substitution away from e-bikes. Member-classified e-bike
   share rose YoY in every paired month after the increase: Feb +3.2pp,
   Mar +1.5pp, Apr +2.8pp (transition Jan +2.3pp). Absolute levels move the
   same way: e-bike rides/day up, classic flat-to-down in most pairs.

2. E-bike-share growth decelerated relative to its pre-event pace: Sep-Dec
   baseline YoY deltas averaged +3.8pp; Feb-Apr headline averaged +2.5pp.
   This is an association only - fleet mix, weather and rider-base changes
   all move the share, and none of them is statistically controlled here.

3. Usage levels fell YoY, but the decline predates the January 2026 event:
   Oct/Nov/Dec 2025 were already -8.1/-7.9/-9.5% vs 2024 (before the Jan 5
   increase); post-event Feb -40.0%, Mar -7.0%, Apr +3.6%; Oct 2026 +7.5%.

4. Measured confounders moved the same direction as the declines:
   - Weather (NOAA ACIS, Central Park, monthly; results/weather_central_park_monthly.json):
     winter 2025-26 was much colder and snowier than 2024-25. Feb 2026:
     22.3" snow vs 7.1", mean min 25.5F vs 29.1F. Jan 2026: 13.9" vs 3.0".
     Dec 2025: 7.2" vs 2.8", min 27.7F vs 32.9F. Oct 2025 was wetter
     (4.08" vs 0.01"). Weather and price effects cannot be separated here.
   - Fleet supply (official monthly operating reports;
     results/operating_reports_supply.json): the average total bike fleet
     (same official metric every month) shrank YoY in every paired month -
     Feb 34,920 -> 26,922 (-23%), Dec 37,057 -> 32,000, Apr 36,644 ->
     34,787 - while active stations grew (2,217 Sep 2024 -> 2,352 Apr 2026).
     This is TOTAL fleet; the reports do not publish the e-bike/classic
     split, so bike-type supply mix is unavailable and e-bike-share
     readings cannot be supply-adjusted.
   - Annual membership counts (same reports): 127,973 Sep 2024 ->
     135,386 Apr 2026; the Jan-Apr 2026 months sit above their 2025
     counterparts. These are counts only; without an untreated
     counterfactual they cannot establish whether churn changed.

## Data quality and exclusions

- For every month, the four rider-by-bike groups sum exactly to total_rides
  (no unknown classifications); skipped malformed rows are 0.03-0.09% of
  rows per month; every CSV part's schema was validated before use;
  duplicates by ride_id: zero in all months.
- Source discrepancy (unexplained): official operating-report trip totals
  are within ~0.25% of my tripdata totals for 2024 months but ~2-6% higher
  in later months. The cause is unknown; the panel uses tripdata
  consistently throughout.
- Station-count anomaly (unexplained): the Jan 2025 report shows 2,693
  active stations vs 2,230 in Feb 2025. Kept verbatim; not used in any
  trend.
- Jersey City / Hoboken rides are not in the NYC monthly files (separate
  JC-* files); the panel is NYC-only.
- Oct 2026 operating report was not yet published at pull time.

## Limits (read with every number)

No untreated control group (system-wide pricing; YoY months carry their own
price events). No rider IDs (aggregate shares only, no individual
switching). Weather and fleet are measured covariates/confounds, not
statistical controls. The Jan 5 per-minute and Jan 28 annual-fee changes
cannot be separated. member_casual is ride-time membership status, not plan
identity. The YoY contrasts measure the 2026 increase on an
already-elevated 2025 baseline, not the full effect of the 2024-2026 price
path.

## Sources

- Tripdata: https://s3.amazonaws.com/tripdata/YYYYMM-citibike-tripdata.zip
  (per-month URLs recorded in each results/tripdata_YYYYMM_aggregate.json)
- Price events: citibikenyc.com/pricechange2026; Gothamist 2024-01-04 and
  2025-01-06; Bloomberg 2024-07-03 (exact URLs in design doc)
- Weather: NOAA ACIS StnData, station KNYC (NY City Central Park),
  monthly means/sums, pulled 2026-11-25 (https://data.rcc-acis.org/StnData)
- Supply/membership: Citi Bike monthly operating reports,
  https://citibikenyc.com/system-data/operating-reports (per-month PDF URLs
  in results/operating_reports_supply.json), pulled 2026-11-25
