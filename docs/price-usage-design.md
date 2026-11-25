# Price increases vs usage: research design

Question (Sam, 2026-11-25): did Citi Bike price increases affect usage, and did
they shift riders off e-bikes onto classic bikes?

This document fixes the design BEFORE the data pulls. Scope: NYC monthly
tripdata around the verified price events, with year-over-year same-month
contrasts as the seasonality control. This is retrospective association
analysis. It cannot isolate causality: no rider-level panel exists (tripdata
has no rider IDs), prices changed system-wide so there is no untreated NYC
control group, and supply (fleet, stations, service area) grew over the same
period. Every result will be stated with those limits.

## Verified price events (member e-bike per-minute, NYC)

| Effective | Member ebike/min | Manhattan cap (<=45min) | Annual membership | Other | Source |
|---|---|---|---|---|---|
| 2024-01-04 | $0.17 -> $0.20 (+17.6%) | -> $4.00 | $205 -> $219.99 (Jan 29) | non-member unlock $4.49->$4.79; >30min $0.26->$0.30 | Gothamist 2024-01-04 https://gothamist.com/news/citi-bike-price-hikes-roll-out-in-nyc-starting-thursday |
| 2024-07-10 | $0.20 -> $0.24 (+20%) | unchanged | unchanged | non-member ebike $0.30->$0.36 | Bloomberg 2024-07-03 https://www.bloomberg.com/news/articles/2024-07-03/lyft-to-raise-nyc-electric-citi-bike-fares-by-20-on-high-costs |
| 2025-01-06 | $0.24 -> $0.25 (+4.2%) | $4 -> $5 | unchanged ($219.99) | non-member classic unlock $4.79->$4.99 | Gothamist 2025-01-06 https://gothamist.com/news/higher-citi-bike-prices-take-effect-in-nyc-what-to-know |
| 2026-01-05 | $0.25 -> $0.27 (+8%) | $5 -> $5.40 | $219.99 -> $239 (Jan 28, +8.6%) | NJ member ->$0.23; reduced-fare ebike ->$0.14; non-member NYC ebike/overage ->$0.41, NJ ->$0.35 | official https://citibikenyc.com/pricechange2026 |
| announced 2027-01-19 | cap -> $3.65 | $3.65 | freeze through 2029-05-26 | | NYC Mayor's Office 2026-11-23 (recorded in bike_fares.ANNOUNCED_2027) |

Cumulative member e-bike rate Jan 2024 -> Jan 2026: $0.17 -> $0.27 (+58.8%).

Not yet verified (extension work): exact NJ member rate before Jan 2026
(page states only the new $0.23); non-member NYC ebike rate in 2025
($0.36 after Jul 2024 per Bloomberg; 2026 page gives only the new $0.41).

## Data coverage (verified live 2026-11-25 via HTTP HEAD)

- Monthly tripdata zips: `https://s3.amazonaws.com/tripdata/YYYYMM-citibike-tripdata.zip`
  - 202409 931MB, 202410 959MB, 202411 690MB, 202412 429MB
  - 202501 395MB, 202506 886MB, 202510 881MB, 202512 388MB
  - 202601 337MB, 202603 548MB; 202610 315MB (already aggregated locally)
  - Same schema family across 2024-2026 (ride_id, rideable_type,
    member_casual, timestamps, station names + lat/lng).
- Jersey City + Hoboken are NOT in the NYC monthly files (bounded sample of
  Oct 2026 part 1: ~0.3% of rows in the JC bounding box, i.e. boundary
  noise). Separate `JC-YYYYMM-citibike-tripdata.zip` files exist for 2026
  (JC-202601 1MB, JC-202610 4MB, verified). JC-202501 returned 404 under
  this pattern, so 2025 JC coverage is unresolved -> NJ differential is an
  extension, not v1.
- Monthly operating reports (trips, fleet size, station counts = supply
  controls): https://citibikenyc.com/system-data/operating-reports is live
  (HTTP 200); reports to be fetched for the design months.
- Weather control: NOAA Central Park monthly mean temperature and
  precipitation (public, one-shot per month).

## v1 scope

Focal event: January 2026 increase (largest combined shock: per-minute +8%,
cap +8%, annual fee +8.6%).

Months (12): Sep-Dec 2025 (pre) + Jan-Apr 2026 (post) as the event window,
and Jan-Apr 2025 as the YoY same-month control. Oct 2026 is already done;
May-Oct 2026 and Sep-Dec 2024 (pre-period YoY control, tests whether the
2024->2025 change continued a trend) are extensions.

## Metrics per month (from aggregate_month_zip output)

- rides per day (usage level)
- e-bike share of rides: overall, and split by member vs casual
  (the substitution signal Sam asked about)
- member vs casual share of rides (annual-fee shock could shift plan mix)
- duration histogram by rider x bike (already produced): do member e-bike
  rides shorten after the increase (rate is per minute), and does the
  <=45-min cap bunching move?

## Identification approach

- Primary contrast: YoY same-month. E-bike share of member rides in
  Jan-Apr 2026 vs Jan-Apr 2025 differences out seasonality at month
  resolution. Both periods sit under elevated prices, so this estimates the
  incremental association of the 2026 increase, not the full price effect.
- Secondary: within 2025-26 season pre/post (Sep-Dec 2025 vs Jan-Apr 2026),
  interpreted only together with the YoY deltas.
- Placebo/trend check (extension): the same YoY contrasts for 2024->2025,
  where the January event was small (+$0.01) but July 2024 was large; a
  smooth pre-existing e-bike-share trend would show up there.
- Confound controls: e-bike share of the active fleet and station count from
  monthly operating reports; the 250-station Bronx/Queens/Brooklyn expansion
  (announced on the 2026 price page) adds both supply and new riders -
  results will note expansion-month timing; Central Park weather for
  weather-driven YoY swings.

## Causal limits (state in every deliverable)

- No untreated NYC control: prices apply system-wide; before/after contrasts
  confound price with supply growth, expansion, weather and trend.
- No rider IDs: cannot track individual switching, only aggregate shares.
- Membership-fee and per-minute changes stack in the same event; their
  separate contributions are not identifiable here.
- NJ (JC/Hoboken) differential is the only candidate within-system
  comparison (smaller increase, $0.23 vs $0.27); held as an extension pending
  2025 JC file coverage and the pre-2026 NJ rate.

## Execution plan

1. Download + aggregate the 12 v1 months with the existing streaming
   aggregator (offline-tested), one result JSON per month in results/.
2. Analysis module `bike_price_usage.py`: loads monthly aggregates, computes
   the metrics and YoY/pre-post contrasts, emits results/price_usage_v1.json.
   Offline fixture tests.
3. Fetch operating reports for supply controls; NOAA weather pull.
4. README point with the limits above; artifact/File only after Main review.
