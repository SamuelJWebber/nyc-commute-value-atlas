# Non-public datasets for causal identification: recommendation and draft requests

Prepared 2026-11-25 for Sam's review. Nothing here has been submitted or sent.
Labels: PUBLIC (verified live this session) / REQUESTABLE (records an agency
is evidenced to hold; FOIL exemptions, redaction and retention not
guaranteed) / HYPOTHESIZED (believed to exist, not verified).

## Verified public sources (checked 2026-11-25)

1. Station availability archive - PUBLIC.
   Kaggle "Citi Bike Stations" (Ethan Rosenthal), observed live on the
   dataset page: license Attribution 4.0 International (CC BY 4.0,
   creativecommons.org/licenses/by/4.0/), files citi_bike_stations_2016
   through 2026 .parquet, ~50M-590M rows/year (~21 GB total), 2-minute GBFS
   polls with bikes/ebikes/docks available and station status flags. The
   uploader states the description text was partly AI-written, so schema and
   file integrity still need verification after download; download requires
   a Kaggle account (none in the vault - Sam's decision).
   https://www.kaggle.com/datasets/rosenthal/citi-bike-stations
2. MTA Subway Hourly Ridership 2020-2024 - PUBLIC.
   https://data.ny.gov/Transportation/MTA-Subway-Hourly-Ridership-2020-2024/wujg-7c2s
   Successor dataset beginning 2025:
   https://catalog.data.gov/dataset/mta-subway-hourly-ridership-beginning-2025
   Station-hour ridership: directly measures lost G riders in event windows.
3. Citi Bike system data + Data Sharing Policy - PUBLIC.
   https://citibikenyc.com/system-data and
   https://citibikenyc.com/data-sharing-policy (broad license for analysis;
   official data contact: bike-data@lyft.com per section 8).
4. NYC Comptroller "Riding Forward" (GBFS-based analysis of June-July 2023) -
   PUBLIC report; its methodology confirms the office collected 15-minute
   GBFS samples for Jun-Jul 2023. Raw extracts: potential records held;
   retention NOT established.
   https://comptroller.nyc.gov/reports/riding-forward-overhauling-citi-bikes-contract-for-better-more-equitable-service/
   Recording method repo: https://github.com/NYCComptroller/citi-bike-gbfs

## Contract evidence for what DOT receives (REQUESTABLE basis)

Amended and Restated Agreement for Bike Share Program (NYC DOT - NYC Bike
Share LLC, 2014 + Amendment 1, 2016; copy hosted at
checksandbalancesproject.org - third-party host, later amendments such as
the 2026 9th Amendment may modify terms):
- DOT receives real-time read-only access to any databases NYCBS uses to
  manage and operate the Program (Section referenced near Appendix G
  service levels). "Access" is not retention; FOIL reaches records DOT
  actually holds.
- Appendix G monthly reports to the City, due the 15th each month, include:
  membership by type/jurisdiction with new signups BY DAY and
  cancellations/expirations; ridership per station/member type/hour;
  trip origin-destination distribution by station; rebalancing operations
  including LIST OF FULL AND EMPTY STATION INSTANCES WITH STATION, START
  TIME, END TIME AND DATE and percent of time stations are full/empty;
  station malfunction lists. These monthly reports are records DOT holds.
- Records retention clause: operational records kept not less than 6 years.

FOIL route (verified page): NYC DOT recommends the NYC OpenRecords portal;
mail fallback Records Access Officer, 55 Water St, 4th floor, NY NY 10041;
appeals foilappeal@dot.nyc.gov. https://www.nyc.gov/html/dot/html/about/foil.shtml
(the portal itself is interactive: https://a860-openrecords.nyc.gov/request/new
did not respond to an automated fetch - file through a browser).

## Ranked missing datasets

A. Station full/empty history - HIGHEST VALUE (removes saturation censoring).
   PUBLIC via the Kaggle archive pending file verification; REQUESTABLE via
   FOIL for Appendix G monthly reports (full/empty instance lists).
B. Membership churn by day/type/jurisdiction - REQUESTABLE via Appendix G
   monthly reports (new members by day; cancellations/expirations).
C. Rebalancing operations - Appendix G gives daily counts and full/empty
   instance lists (records DOT holds). Per-move staff logs: HYPOTHESIZED at
   Lyft only; public tripdata is already cleaned of staff trips.
D. Rider-linked trips (persistent anonymized rider key) - CONFIRMED ABSENT
   from public tripdata; Lyft-internal granularity HYPOTHESIZED. Privacy
   risk is real; request privacy-preserving aggregates only, via voluntary
   route. FOIL does not reach Lyft's internal systems.
E. Internal analyses of G-closure impacts - HYPOTHESIZED at MTA/Lyft; low
   priority since hourly ridership is public.

## Draft requests (for Sam's review - NOT submitted; event-scoped per review)

### Draft 1 - FOIL to NYC DOT (OpenRecords portal)
"All monthly reports delivered to the City by NYC Bike Share, LLC / Lyft,
Inc. pursuant to Appendix G (Reporting Requirements) of the Amended and
Restated Agreement for Bike Share Program (PIN 84109MBAD390) for the
reporting months May 2024 through October 2024 and April 2026 through the
present, including membership, ridership, rebalancing operations (including
lists of full and empty station instances), and station maintenance
sections, in native electronic format (CSV/spreadsheet/database export
where applicable). This request excludes any records identical to those
already published at citibikenyc.com/system-data."

### Draft 2 - Voluntary research request to Lyft (bike-data@lyft.com)
"I am conducting an independent causal study of how subway service changes
affect Citi Bike usage, using your published trip histories under the Data
Sharing Policy. Two privacy-preserving extracts would strengthen the study:
(1) for defined G-train closure windows, an aggregate measure (no row-level
data) of the share of riders active near closed stations who changed
departure/arrival station or time-of-day relative to their own baseline;
(2) monthly new-member and cancellation counts by plan type and coarse
geography. I am not requesting rider identities, demographics, or
trip-level linkage, and will follow any data-sharing terms you require."

### Draft 3 - NYC Comptroller (direct ask first, FOIL backup)
"Your 'Riding Forward' report was built on recorded Citi Bike GBFS feeds
(June-July 2023, 15-minute samples). Are the underlying station-status
extracts available for research use? If not, I will replicate the recording
with your published GitHub template."

## Recommended order
1. Verify the Kaggle archive after download (Sam's Kaggle account needed) -
   if sound, gap A closes without any request; integrate 2024+2026 into the
   pilot.
2. Pull public MTA hourly ridership for G stations into the E1/E6 design.
3. Sam reviews drafts 1-3; submit only on approval.
