# Non-public datasets for causal identification: recommendation and draft requests

Prepared 2026-11-25 for Sam's review. Nothing here has been submitted or sent.
Each dataset is marked CONFIRMED (existence verified from a primary source) or
HYPOTHESIZED (strong reason to believe it exists, not verified).

## First: check what is already public

1. Station availability history (the pilot's biggest identified gap).
   CLAIMED PUBLIC, files not yet independently verified: Kaggle dataset
   "Citi Bike Stations" (Ethan Rosenthal) - 2-minute GBFS polls 2016-2026,
   ~3.9B rows, yearly parquet with num_bikes_available, num_ebikes_available,
   num_docks_available, is_renting, capacity. The uploader notes the dataset
   description was partially AI-written; schema, file integrity, gaps and
   license need verification before reliance. Download requires a Kaggle
   account. The author's documented collection history (ethanrosenthal.com,
   NYC Open Data 2022 talk) corroborates the collector, not the files.
   Source: https://www.kaggle.com/datasets/rosenthal/citi-bike-stations
2. MTA subway hourly ridership: PUBLIC and confirmed - station-hour
   ridership 2020-2024 (data.ny.gov/wujg-7c2s) and beginning 2025
   (catalog.data.gov "MTA Subway Hourly Ridership: Beginning 2025").
   Directly measures the G closure's lost riders - a treatment-intensity
   cross-check no Citi Bike data can provide.
3. NYC Comptroller "Riding Forward" (2024): PUBLIC report built on
   recorded GBFS feeds; their GitHub repo (NYCComptroller/citi-bike-gbfs)
   documents the recording method and lets us record our own going forward.
   CONFIRMED the Comptroller held recorded GBFS extracts for their 2024
   analysis window; the underlying extracts are not published.
4. Official Citi Bike system data: trip histories (already in use),
   real-time GBFS, monthly operating reports. NYCBS Data Use Policy governs.

## Ranked missing datasets

### A. Station availability archive 2024-2026 - VALUE: removes saturation censoring in E1/E6
- Status: likely SOLVED PUBLICLY by the Kaggle archive pending verification;
  Comptroller extracts cover part of 2024 (FOIL/direct ask as fallback).
- Route: verify + download via Kaggle (Sam's account); no FOIL needed.

### B. Rebalancing operations log - VALUE: separates supply moves from demand in every event window
- HYPOTHESIZED as held by Lyft (dispatch/ops records certainly exist).
  Trip histories are already cleaned of staff trips, so moves are invisible
  in public data. NYC DOT may receive rebalancing metrics under the
  operating agreement (CONFIRMED agreement requires performance reporting;
  granularity of what DOT holds unverified).
- Route: FOIL NYC DOT for submitted reports; voluntary Lyft ask for raw logs.

### C. Rider-linked trips (anonymized persistent rider key) - VALUE: individual substitution, the only direct mode-shift evidence
- HYPOTHESIZED granularity at Lyft; CONFIRMED not in public tripdata (no IDs).
- Privacy: re-identification risk is real; expect refusal of row-level data.
  A privacy-preserving aggregate (e.g., share of riders active in a closure
  window who shifted stations/time-of-day) is a more viable ask.
- Route: voluntary Lyft research request ONLY; FOIL does not reach private
  Lyft systems and a city-held copy would raise the same privacy exemptions.

### D. Membership cohort aggregates (signups/cancellations by month, plan type, home geography)
- PARTIALLY PUBLIC: monthly operating reports carry membership totals.
  Finer churn/geography HYPOTHESIZED at Lyft; DOT may receive some.
- Route: FOIL DOT for submitted membership reporting; Lyft for finer cuts.

### E. Internal analyses of G-closure impacts - VALUE: ready-made treatment measurements to validate against
- HYPOTHESIZED at MTA/NYCT (planning analyses around closures) and at Lyft.
- Route: optional MTA FOIL; low priority since ridership data is public.

## FOIL vs voluntary (verified)

- NYC DOT records: FOIL via OpenRecords portal (recommended by DOT) or mail
  to Records Access Officer, 55 Water St, 4th floor, NY NY 10041; appeals to
  foilappeal@dot.nyc.gov. FOIL reaches records the agency HOLDS, including
  contractor submissions; it cannot compel Lyft's internal systems.
- Lyft/Citi Bike: private company; voluntary research/data request only
  (no compulsion). Contact via citibikenyc.com / Lyft research channels.
- MTA/NYCT: FOIL-able, but hourly ridership is already public.
- NYC Comptroller: FOIL-able for their recorded GBFS extracts; a direct
  request may be faster given they published the method.

## Draft requests (for Sam's review - NOT submitted)

### Draft 1 - FOIL to NYC DOT (OpenRecords portal)
Records request: "All records received by NYC DOT from Lyft, Inc. (or its
subsidiary operating Citi Bike, including Motivate) pursuant to the Citi
Bike operating/franchise agreement between January 1, 2024 and the present,
specifically: (1) periodic operating or performance reports, including
fleet, membership, ridership, rebalancing, and station availability metrics,
excluding any records already published at citibikenyc.com/operating-reports;
(2) any station-level availability data, GBFS archives, or extracts
submitted to or maintained by DOT; (3) correspondence or analyses concerning
the effect of G train service changes (summer 2024 and 2026 weekends) on
Citi Bike operations or ridership. I request records in their native
electronic format (CSV/parquet/database export where applicable)."

### Draft 2 - Voluntary research data request to Lyft/Citi Bike
"I am conducting an independent causal study of how subway service changes
affect Citi Bike usage, using your published trip histories. Two
privacy-preserving extracts would make the study substantially stronger:
(1) an aggregate, non-row-level measure for defined event windows: the share
of riders active near closed G stations who changed their departure station,
arrival station, or time-of-day relative to their own prior baseline;
(2) monthly membership sign-up and cancellation counts by plan type and, if
possible, coarse geography (ZIP3). I am not requesting rider identities,
demographics, or row-level trip linkages. Happy to follow any data-sharing
agreement or IRB-style review you require." (Route: Citi Bike/Lyft contact,
research inquiry framing.)

### Draft 3 - NYC Comptroller direct ask (fallback for A)
"The 'Riding Forward' report was built on recorded Citi Bike GBFS feeds.
Are the underlying station-status extracts (2024 recording window) available
for research use, or should I replicate the recording with your published
GitHub template?" (Direct contact first; FOIL to the Comptroller as backup.)

## Recommended order
1. Verify the Kaggle archive (license, schema, gaps) - if real, gap A closes
   without any request. Integrate 2024/2026 availability into the pilot.
2. Pull MTA hourly ridership for G stations (public) into the E1/E6 design.
3. Sam reviews drafts 1-3; submit only after approval (nothing sent yet).
