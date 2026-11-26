"""Verification run 22 (ledger: docs/verification/README.md).

Re-derives the E5 2026 fare-change NEAR_SUBWAY_250M group size and pre/post
percent change from the saved station-day panels (202411, 202412, 202501,
202502, 202511, 202512, 202601, 202602) plus data/subway_stations.json, and asserts they match the
committed results/e5_fare_2026_did.json headline_2026 figure.
Independently written check code; descriptive computation integrity only.
Recovered from the 2026-11-25 verification session; group assignment was
corrected to the module's full 8-panel set after the recovery run exposed
a boundary station whose modal coordinates shift between panel subsets
("Bailey Ave & W 238 St", 235 m vs 253 m from the nearest subway stop).
Run from the repo root:

    python3 docs/verification/checks/run22_e5_near_check.py
"""
import json
import math

p = {}
# Group assignment uses the same 8 panels as the module (202411..202602):
# modal station coordinates can shift between panel sets and move a
# boundary station across the 250 m line.
for mm in ("202411", "202412", "202501", "202502", "202511", "202512", "202601", "202602"):
    d = json.load(open(f"results/station_day_{mm}.json"))
    for n, st in d["stations"].items():
        p.setdefault(n, {"days": {}, "lat": st["lat"], "lng": st["lng"]})["days"].update(st["days"])
subs = json.load(open("data/subway_stations.json"))
sc = [(float(r["gtfs_latitude"]), float(r["gtfs_longitude"])) for r in subs]


def hav(a, b):
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0] - a[0])
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


near = [n for n, s in p.items() if min(hav((s["lat"], s["lng"]), c) for c in sc) <= 250]
hol = [("2025-11-27", "2025-11-28"), ("2025-12-22", "2026-01-01")]


def days(lo, hi):
    return [
        d
        for d in sorted({day for s in p.values() for day in s["days"]})
        if lo <= d <= hi and not any(a <= d <= b for a, b in hol)
    ]


pre = days("2025-11-10", "2025-12-31")
post = days("2026-01-05", "2026-02-13")
# Module counts only stations with rides in the pre+post window (active filter).
near = [n for n in near if sum(p[n]["days"].get(d, {}).get("rides", 0) for d in pre + post) > 0]
gm = lambda ds: sum(sum(p[n]["days"].get(d, {}).get("rides", 0) for d in ds) / len(ds) for n in near) / len(near)
prm, psm = gm(pre), gm(post)
o = json.load(open("results/e5_fare_2026_did.json"))
assert len(near) == o["headline_2026"]["NEAR_SUBWAY_250M"]["n_stations"], (len(near), o["headline_2026"]["NEAR_SUBWAY_250M"]["n_stations"])
assert round(100 * (psm - prm) / prm, 2) == o["headline_2026"]["NEAR_SUBWAY_250M"]["pct_change"], (
    round(100 * (psm - prm) / prm, 2),
    o["headline_2026"]["NEAR_SUBWAY_250M"]["pct_change"],
)
print("check PASS: n =", len(near), "pct =", round(100 * (psm - prm) / prm, 2), "pre days:", len(pre), "post days:", len(post))
