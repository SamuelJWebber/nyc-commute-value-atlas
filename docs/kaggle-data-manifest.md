# Kaggle GBFS station-status archive — data manifest

Source dataset: Ethan Rosenthal, "Citi Bike Stations", Kaggle.
Dataset page: https://www.kaggle.com/datasets/rosenthal/citi-bike-stations
License: CC BY 4.0 (attribute Ethan Rosenthal / link dataset page in deliverables).
Dataset version: 3 (per Data Explorer, 21.56 GB total, 11 yearly parquet files).
Downloaded: 2026-11-25 via authenticated Kaggle API route
`/api/v1/datasets/download/rosenthal/citi-bike-stations?datasetVersionNumber=3&fileName=<file>`
(Kaggle sign-in required; unauthenticated requests redirect to login. Re-download
requires repeating the signed-in flow; files are NOT in git — see data/kaggle/ in .gitignore).

## Local files

| file | bytes | sha256 | rows | stations | fetched_at range (UTC) |
|---|---|---|---|---|---|
| data/kaggle/citi_bike_stations_2024.parquet | 4,234,418,129 | 962ddf06a08ab290ff2f2082b90907defe16bb459d0998f128bacc39235b0a0e | 584,142,733 | 2,299 | 2024-01-01 00:00:22 – 2024-12-31 23:58:22 |
| data/kaggle/citi_bike_stations_2025.parquet | 4,346,690,749 | 9663160362d1ccb94431f79134b2dd197116e4b8a5b0c7a20126a185dc859209 | 593,469,003 | 2,354 | 2025-01-01 00:00:22 – 2025-12-31 23:58:22 |
| data/kaggle/citi_bike_stations_2026.parquet | 3,160,953,248 | cd6ad64ea6ed15278c7ecc3857e6bde16417dc5a16f144c69450930e85fd5082 | 469,086,327 | 2,563 | 2026-01-01 00:00:22 – 2026-09-27 23:58:30 |

Verified 2026-11-25 with DuckDB (row counts, distinct stations, min/max fetched_at,
PAR1 magic at file head/tail, 2-minute median poll gap on sample). The 2025 file was
fetched 2026-11-25 17:14 UTC-5 via the same /api/v1/datasets/download URL; the request
succeeded with no auth cookie sent, so the sign-in requirement noted above may be
relaxed for this endpoint - re-download may still require the signed-in flow.

Schema: 23 columns incl. station_id, num_bikes_available, num_ebikes_available,
num_bikes_disabled, num_docks_available, num_docks_disabled, is_installed,
is_renting, is_returning, station_status_last_reported, station_name, lat, lon,
legacy_id, fetched_at (UTC). Timestamps are UTC; convert to America/New_York for
local-hour work. station_id numeric until 2023-02, UUIDs from 2023-03; legacy_id
bridges the switch.

## Known coverage caveats (from uploader's data card + our audits)

- Archive ends 2026-09-27. October/November 2026 are NOT covered — current-window
  analyses need tripdata or live GBFS instead.
- Uploader: pre-Aug-2019 data hour-accurate only; gaps Jun-Sep 2017 and Jan 2018;
  Aug-Sep 2023 duplicate artifact. (We hold only 2024 + 2025 + 2026 locally; 2016-2023
  files exist in the dataset but are not downloaded.)
- Uploader used AI assistance to rebuild the pipeline (self-declared on the card).
- Our 2024 audit on the 46 G-closure analysis stations (12 treated + 34 unique
  matched controls): all present; median station has ~263.5k polls (full-year
  expectation ~263,520). 13 inter-poll gaps >10 min all year; gaps >1h:
  Kent Ave & Grand St (147h, ends 2024-05-07), Kent Ave & Division Ave (144h,
  ends 2024-05-07; plus 22h on 2024-08-04), Front St & Jay St (122h, ends
  2024-05-06), Bedford Ave & Nassau Ave (93h, ends 2024-04-30), 31 St & Broadway
  (29h, 2024-02-03), Church St & Worth St (24h, 2024-05-03). The simultaneous
  May 6-7 multi-station gaps look like a collector-side outage. Phase 1 window
  (2024-06-28 21:45 EDT – 2024-07-05 21:45 EDT) has no >1h gap on any of the 46
  stations (~5,042 polls each vs ~5,040 expected). Phase 2 (Jul 5-Aug 11) has one
  >1h gap (Kent Ave & Division Ave, 22h from 2024-08-04).
- Hoboken PATH-closure window audit on 2025 file (2026-11-25): both terminal stations
  (Hudson St & Hudson Pl, River St & Hudson Pl) polled continuously all 25 closure days
  (18,150 polls each, no inter-poll gap >10min), is_installed=1.0 throughout, is_renting
  100% (Hudson) / 96.3% (River) of polls, avg bikes available 10.4 / 12.1, empty-poll
  share 0.7% / 7.3%, avg docks free 12.1 / 22.7. Terminals stayed open and stocked.
- Per-station row-count distribution 2024: min 1 (artifact rows), p5 ~182.7k,
  median/max 263,528 — tail stations installed/removed mid-year, not necessarily
  outages. Full station/time gap-window audit across all 2,299 stations still
  pending (needs batched compute; previous whole-file window pass OOM'd).
