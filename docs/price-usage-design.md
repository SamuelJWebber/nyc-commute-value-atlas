# Price increases vs usage: research design

Question (Sam, 2026-11-25): did Citi Bike price increases affect usage, and did
they shift riders off e-bikes onto classic bikes?

This document fixes the design BEFORE the data pulls. Scope: NYC monthly
tripdata around the verified price events, analyzed as a DESCRIPTIVE YoY
event study: same-calendar-month comparisons across years, with matched
pre/post seasonal baselines on both sides of each January event. This is
retrospective association analysis. It cannot isolate causality: no
rider-level panel exists (tripdata has no rider IDs), prices changed
system-wide so there is no untreated NYC control group (the YoY comparison
months have their own price events - they are treated baselines, not
controls), and supply (fleet, stations, service area) grew over the same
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
The January 2026 event has TWO separate effective dates: per-minute/cap
rates on Jan 5, the annual membership fee on Jan 28. January 2026 is
therefore a fractional-treatment month at monthly resolution (4 days at old
rates, 23 days partially treated, full stack only from Jan 28); it is
reported but excluded from headline pre/post averages in a sensitivity cut.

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

Focal event: the January 2026 increase (per-minute +8% and cap +8% on
Jan 5; annual fee +8.6% on Jan 28). No claim is made that it is the largest
shock; the July 2024 per-minute increase (+20%) was larger on that margin,
and no comparable impact basis exists for ranking the combined events.

Months (16): Sep-Dec 2024 and Sep-Dec 2025 give matched pre/post seasonal
baselines on both sides of the Jan 2025 and Jan 2026 events; Jan-Apr 2025
and Jan-Apr 2026 give the post-event winter/spring months. Oct 2026 is
already aggregated. May-Oct 2026 is an extension.

Per-month data quality: HTTP HEAD only proves a zip exists. Each downloaded
month is validated before use: expected CSV columns present in every part,
row counts, skipped/malformed row counts and duplicate-ride counts recorded
in the result JSON as data-quality evidence; a month that fails validation
is reported, not silently used.

## Metrics per month (from aggregate_month_zip output)

- rides per day (usage level)
- e-bike share of rides: overall, and split by member vs casual
  (the substitution signal Sam asked about)
- member vs casual share of rides. member_casual is the rider's
  membership status at ride time, NOT plan identity: it cannot separate
  annual from monthly members, so it cannot measure an annual-fee response;
  it is reported only as the member-classified ride share, with that
  qualification.
- ABSOLUTE rides/day for each bike type alongside every share. A falling
  e-bike share can come from fleet-mix changes or classic-rider growth
  rather than individual switching; levels plus fleet supply denominators
  (below) are required before reading a share shift as substitution.
- duration histogram by rider x bike (already produced): do member e-bike
  rides shorten after the increase (rate is per minute), and does the
  <=45-min cap bunching move?

## Identification approach

- Primary contrast: YoY same-month, e.g. e-bike share of member-classified
  rides in Jan-Apr 2026 vs Jan-Apr 2025, which differences out seasonality
  at month resolution. Both sides sit under treated baselines (the Jan 2025
  event applies to the 2025 months), so this is the association of the 2026
  increase on an already-treated baseline, not a treated-vs-control estimate
  and not the full price effect.
- Matched seasonal baseline: Sep-Dec 2024 vs Sep-Dec 2025 (both pre the
  respective January events, but the 2025 months carry the July 2024 +
  Jan 2025 rates) shows the YoY change WITHOUT a new January shock between
  them; comparing that delta to the Jan-Apr YoY delta is the core
  descriptive structure. January months are fractional-treatment and shown
  separately.
- Trend check: the Sep-Dec 2024 -> Sep-Dec 2025 delta itself describes the
  e-bike-share trend across the July 2024 + Jan 2025 events; a smooth
  pre-existing upward or downward share trend would qualify any Jan 2026
  reading.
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

1. Download + validate + aggregate the 15 remaining v1 months with the
   existing streaming aggregator (offline-tested), one result JSON per
   month in results/; validation failures are reported, not worked around.
2. Analysis module `bike_price_usage.py`: loads monthly aggregates, computes
   the metrics and YoY/pre-post contrasts, emits results/price_usage_v1.json.
   Offline fixture tests.
3. Fetch operating reports for supply controls; NOAA weather pull.
4. README point with the limits above; artifact/File only after Main review.
