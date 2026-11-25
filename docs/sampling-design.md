# Availability sampling design (proposal, not yet running)

Status: proposed 2026-11-24. No recurring collection has been
scheduled; this design is a proposal only and nothing is running.

## Honest coverage of what exists today

bike_series collects ONE manual GBFS snapshot per work session, at whatever
hour the session runs. The series currently has n=1 (2026-11-24 15:03 ET).
One snapshot a day at roughly the same hour CANNOT fill a time-of-day
picture, no matter how many weekdays it runs; it only tracks that hour.
All series outputs must be read with that coverage label.

## Proposed design (if approved)

- Windows: 4/day - morning peak 8-9am ET, midday 12-1pm, evening peak
  5-6pm, late evening 9-10pm - plus one weekend day per week.
- Collection days (concrete, if approved): 10 consecutive weekdays plus the
  2 intervening weekend days, start date set at approval. That yields 10
  observations per weekday window and 2 per weekend window per neighborhood.
  These counts describe the sample only; they are NOT a power calculation
  and do not validate any statistical claim. Every output from this series
  stays labeled exploratory regardless of n.
- Cost: each collection is 2 GBFS GETs; no account, no rate-limit concern at
  4/day (GBFS feeds are published for public polling at minutely cadence).
- Output: bike_series summarize_by_hour over the accumulated JSONL, read as
  descriptive patterns for these specific days only - not estimates of
  typical availability, since 2 chosen weeks can be atypical (holidays,
  weather, service changes).
- Reversibility: stop the collector, keep the data.

## Historical availability archive (found 2026-11-24)

GBFS live collection is NOT the only path to historical availability.
github.com/dlevine01/archive-citibike-gbfs pulled Citi Bike
station_status + station_information every 15 minutes and stored raw JSON
per snapshot - but VERIFIED STALE via the GitHub API today: collection ran
June 2023 to 2023-09-10 (final commit message "turn off"), ~1.1 GB repo.
It covers one 2023 summer only; the system has changed materially since
(ebike share), so it cannot answer current availability questions, though
it can calibrate 2023-era peak patterns against 2023 tripdata. Same
author's github.com/nyccomptroller/citi-bike-gbfs is a collection template
plus the NYC Comptroller's method, not a hosted dataset. The NABSA GBFS
issue #83 thread confirms historical station_status is generally only
available when someone logged it. Conclusion: no recent archive was found in the sources checked
(dlevine01/archive-citibike-gbfs, nyccomptroller/citi-bike-gbfs, NABSA
GBFS issue #83); forward availability questions need either a new
collector (this proposal) or reliance on tripdata plus the stale 2023
archive for historical context only.

## Historical usage: monthly trip files

Usage (trips), as opposed to availability, comes from Citi Bike's published
monthly trip-data CSVs (https://citibikenyc.com/system-data, verified live
2026-11-24; files at s3.amazonaws.com/tripdata/index.html). These carry
per-trip start/end station and time, so usage-vs-price analysis (rides per
station per month against fare changes) uses them rather than GBFS, which
only ever shows the present. Download size is the constraint (hundreds of MB
per month); process one month first (most recent) before any bulk pull.

## Update 2026-11-24: first monthly trip-data analysis (October 2026)

results/tripdata_202610_aggregate.json: 5,085,486 rides in October 2026
(source: s3.amazonaws.com/tripdata/202610-citibike-tripdata.zip, published
2026-11-05). 82.2% member rides; 73.5% ebike; weekday peaks 8-9am and
5-6pm (Thursday busiest, Sunday quietest). Neighborhood rollup joins the
trip file's own start-station coordinates (tripdata uses legacy short
station IDs that no longer match current GBFS IDs) into the same NTA
catchments as the availability analysis; 3.09M rides start outside the 36
curated catchments and are counted as unmatched, so neighborhood shares are
shares of the covered area, not the city. Sam's anchors: East Village
249,399 ride starts, Park Slope 90,765.

Implication for the sampling proposal: trip files record rides, not empty
docks, so usage and availability are separate questions. Tripdata already
answers the USAGE time-of-day question that one-snapshot-per-day could
never answer, and it can be backfilled monthly at no recurring cost.
Availability has a historical archive (see above), so even there a new
recurring collector is only justified for forward continuity, not history.

## Update 2026-11-24 (later): per-ride durations added

results/tripdata_202610_aggregate.json now carries duration stats per
rider|bike bucket (ended_at - started_at, local NYC; 923 outlier rides
excluded at >=24h or negative; timestamps may carry fractional seconds).
October 2026 means (observed ride duration, not necessarily billed time):
member classic 11.5 min, member ebike 11.6 min, casual ebike 16.9 min,
casual classic 22.0 min. Member classic rides stay mostly short: 96.2%
finish within 30 min, 1.2% exceed the 45-min included window.

PRELIMINARY, not a conclusion: member ebike rides totaled 35,186,599
minutes; multiplying by the verified $0.27/min standard member rate gives
~$9.5M - a HYPOTHETICAL GROSS TARIFF CALCULATION, not an established upper
bound (it ignores every applicable discount, cap, promotion and plan;
Lyft Pink members get >=25% off ebike minutes; per-plan splits are not
possible from tripdata). It also CANNOT show that minute fees dominate any
individual rider's cost: that needs member counts, annual-fee allocation
across riders, and the plan mix, none of which tripdata contains. What it
does establish: the aggregate scale of OBSERVED member ebike ride minutes
(tripdata shows ride duration; which of those minutes were actually billed
depends on each rider's plan, promotions and caps, which tripdata does not
contain) is large relative to the $239 annual fee per member, and
per-rider dominance is an open question requiring membership data.

Outlier rule: durations >=24h or negative, or unparseable timestamps, are
excluded; counts are recorded per rider|bike group in the results JSON
(duration.outliers_by_group): 511 member-classic, 404 casual-classic,
6 casual-ebike, 2 member-ebike.
