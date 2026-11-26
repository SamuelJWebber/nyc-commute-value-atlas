"""Verification run 20 (ledger: docs/verification/README.md).

Re-derives the A51 F/M route-swap 53ST_UP pre-window mean from the saved
station-day panels (results/station_day_202511.json, station_day_202512.json)
and asserts it matches the committed results/fm_swap_2025_did.json
headline_no_holiday figure. Independently written check code; descriptive
computation integrity only. Recovered verbatim from the 2026-11-25
verification session. Run from the repo root:

    python3 docs/verification/checks/run20_fm_swap_check.py
"""
import json
from datetime import date

p = {}
for mm in ("202511", "202512"):
    d = json.load(open(f"results/station_day_{mm}.json"))
    for n, st in d["stations"].items():
        p.setdefault(n, {"days": {}, "lat": st["lat"], "lng": st["lng"]})["days"].update(st["days"])
o = json.load(open("results/fm_swap_2025_did.json"))
names = sorted({b for m in o["station_mapping"]["53ST_UP"] for b in m["bike_stations"]})
days = [
    d
    for d in sorted({day for st in p.values() for day in st["days"]})
    if date.fromisoformat(d).weekday() < 5 and "2025-11-10" <= d <= "2025-12-05"
]
vals = [sum(p[n]["days"].get(d, {}).get("rides", 0) for d in days) / len(days) for n in names]
recomp = round(sum(vals) / len(vals), 3)
assert recomp == o["headline_no_holiday"]["53ST_UP"]["pre"], (recomp, o["headline_no_holiday"]["53ST_UP"]["pre"])
print("check PASS:", recomp)
