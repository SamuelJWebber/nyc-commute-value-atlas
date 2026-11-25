# Citi Bike causal study - analysis code and how to rerun

This document describes the exact Python code behind the results in the
"Citi Bike causal study" page (repo commit f7875de, 2026-11-25). Every
result file named on the page is produced by one of the modules listed
below. Code only: no data files, no credentials. No API key is needed;
one optional environment variable (NYC_OPEN_DATA_APP_TOKEN) only raises
rate limits in fetch.py and nothing here requires it.

## Requirements

- Python 3.12+
- pip install numpy matplotlib duckdb
  (everything else is the Python standard library)

## Data inputs (download from the public sources)

1. Citi Bike trip histories: https://citibikenyc.com/system-data
   - NYC monthly zips: YYYYMM-citibike-tripdata.zip
   - Jersey City / Hoboken zips: JC-YYYYMM-citibike-tripdata.csv.zip
     (the NYC files contain no NJ stations - verified)
2. Station availability archive (dock/bike status):
   Kaggle "Citi Bike Stations" (CC BY 4.0),
   https://www.kaggle.com/datasets/rosenthal/citi-bike-stations
3. MTA hourly subway ridership (closure detection):
   https://catalog.data.gov/dataset/mta-subway-hourly-ridership-beginning-2025
4. Weather: fetched over HTTP from the Iowa Environmental Mesonet (IEM)
   ASOS endpoint for KNYC (mesonet.agron.iastate.edu); per-report
   selection and QC rules are documented in the "rules" block of the
   output JSON.

## Build order (each step's output is the next step's input)

1. Station-day panels, one per month:
   python src/nyc_atlas/bike_station_day.py <month-zip-path> results/station_day_YYYYMM.json
   (same module for the JC zips -> results/station_day_jcYYYYMM.json)
2. G closure detection from MTA ridership:
   python src/nyc_atlas/g_closure_detection.py
3. Weather daily aggregates:
   python src/nyc_atlas/weather_daily.py
4. Studies and figures (commands verified against the modules' argument
   handling on 2026-11-25):
   - python src/nyc_atlas/g_pilot_classification.py
   - python src/nyc_atlas/g_pilot_analysis.py [radius=250] [outcome=log_rides] [cohorts=1,2,3] [noboundary]
   - python src/nyc_atlas/g_pilot_matching.py [radius=250] [cohort=1]
   - python src/nyc_atlas/g_pilot_figures.py
   - python src/nyc_atlas/g_weekend_study.py <cohort-name>
     (cohort names are the COHORTS dict keys in that file, e.g.
     north_julaug2025, south_jan2026, north_febmar2026_snsens)
   - python src/nyc_atlas/congestion_pause_study.py
   - python src/nyc_atlas/path_hoboken_study.py [radius=250]
   - python src/nyc_atlas/path_hoboken_inference.py
   - python src/nyc_atlas/path_hoboken_figures.py
   - python src/nyc_atlas/hoboken_supply_deepdive.py
   - python src/nyc_atlas/bike_price_usage.py
   - python src/nyc_atlas/blizzard_descriptive.py

## Result file -> script mapping

- g_closure_detection.json ............ g_closure_detection.py
- g_pilot_eventstudy_*.json ........... g_pilot_analysis.py
- g_station_classification.json ....... g_pilot_classification.py
- g_pilot_matching_c1_r250.json ....... g_pilot_matching.py
- pilot figures (PNG) ................. g_pilot_figures.py
- g_weekend_*_did.json ................ g_weekend_study.py <cohort>
- congestion_pause_2024_did.json ...... congestion_pause_study.py
- path_hoboken_2025_did_r250/r500.json  path_hoboken_study.py <radius>
- path_hoboken_2025_inference_r250.json path_hoboken_inference.py
- Hoboken figures (PNG) ............... path_hoboken_figures.py
- hoboken_terminal_supply_windows.json  hoboken_supply_deepdive.py
- price_usage_v1.json and
  operating_reports_supply.json ....... bike_price_usage.py
- station_day_*.json panels ........... bike_station_day.py
- weather_knyc_daily_2026.json ........ weather_daily.py (IEM source)
- blizzard_2026_descriptive.json ...... blizzard_descriptive.py
    Note: the blizzard numbers were originally computed interactively.
    blizzard_descriptive.py was reconstructed on 2026-11-25 from the
    saved inputs and verified to reproduce the committed JSON exactly
    (all 9 snow-flag days, identical rides/baselines/ratios). It is a
    reconstruction, not the original historical script.

Supporting modules: bike_cost.py, bike_fares.py, bike_flow.py,
bike_series.py, bike_trips.py, bike_value.py, geo.py, scoring.py,
render.py, tools/aggregate_historical_month.py.

## Method notes baked into the code

- Treatment windows come only from subway-side data (MTA ridership /
  official notices), never from Citi Bike outcomes.
- All estimates are associations with station-clustered intervals unless
  a module docstring says otherwise; the G-pilot and A48 runs failed
  their diagnostics and the code keeps those failures in the output.
- Trip data has no rider IDs or GPS; NJ stations live in the JC-* files.
