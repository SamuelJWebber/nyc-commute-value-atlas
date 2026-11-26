"""Verification run 21 (ledger: docs/verification/README.md).

Re-derives the E2 congestion-pricing-launch treated-CBD station count and
pre/post percent change by hand from the saved station-day panels
(202411, 202412, 202501, 202502) and asserts both match the committed
results/e2_congestion_2025_did.json headline_all_days figure.
Independently written check code; descriptive computation integrity only.
Recovered verbatim from the 2026-11-25 verification session. Run from the
repo root:

    python3 docs/verification/checks/run21_e2_cbd_check.py
"""
import json

p = {}
for mm in ("202411", "202412", "202501", "202502"):
    d = json.load(open(f"results/station_day_{mm}.json"))
    for n, st in d["stations"].items():
        p.setdefault(n, {"days": {}, "lat": st["lat"], "lng": st["lng"]})["days"].update(st["days"])
cbd = [n for n, s in p.items() if 40.700 <= s["lat"] <= 40.764 and -74.020 <= s["lng"] <= -73.940]
hol = [("2024-11-28", "2024-11-29"), ("2024-12-22", "2025-01-01")]


def days(lo, hi, skip=True):
    out = []
    for d in sorted({day for s in p.values() for day in s["days"]}):
        if lo <= d <= hi and not (skip and any(a <= d <= b for a, b in hol)):
            out.append(d)
    return out


pre = days("2024-11-04", "2025-01-03")
post = days("2025-01-06", "2025-02-14", skip=False)
gm = lambda names, ds: sum(sum(p[n]["days"].get(d, {}).get("rides", 0) for d in ds) / len(ds) for n in names) / len(names)
prm, psm = gm(cbd, pre), gm(cbd, post)
print("n_cbd:", len(cbd), "recomputed pct:", round(100 * (psm - prm) / prm, 2))
o = json.load(open("results/e2_congestion_2025_did.json"))
assert len(cbd) == o["headline_all_days"]["TREATED_CBD"]["n_stations"]
assert round(100 * (psm - prm) / prm, 2) == o["headline_all_days"]["TREATED_CBD"]["pct_change"]
print("check PASS")
