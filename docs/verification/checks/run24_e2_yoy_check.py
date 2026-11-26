"""Verification run 24 (ledger: docs/verification/README.md).

Re-derives the E2 pct-change differentials for BOTH the event window and
the year-ago reference window from the saved station-day panels
(202311, 202312, 202401, 202402, 202411, 202412, 202501, 202502) and
asserts they match the committed results/e2_congestion_2025_did.json.
Independently written check code; descriptive computation integrity only.
Recovered verbatim from the 2026-11-25 verification session. Run from the
repo root:

    python3 docs/verification/checks/run24_e2_yoy_check.py
"""
import json
from datetime import date

CBD = {"lat": (40.700, 40.764), "lng": (-74.020, -73.940)}


def inCBD(s):
    return CBD["lat"][0] <= s["lat"] <= CBD["lat"][1] and CBD["lng"][0] <= s["lng"] <= CBD["lng"][1]


def load(months):
    st = {}
    for mm in months:
        d = json.load(open(f"results/station_day_{mm}.json"))
        for n, s in d["stations"].items():
            st.setdefault(n, {"lat": s["lat"], "lng": s["lng"], "days": {}})["days"].update(s["days"])
    return st


def pct_did(st, pre, post, hol):
    alld = sorted({d for s in st.values() for d in s["days"]})

    def days(lo, hi):
        return [d for d in alld if lo <= date.fromisoformat(d) <= hi and not any(a <= date.fromisoformat(d) <= b for a, b in hol)]

    pd_, po_ = days(*pre), days(*post)

    def gm(names, ds):
        vs = [sum(st[n]["days"].get(d, {}).get("rides", 0) for d in ds) / len(ds) for n in names]
        return sum(vs) / len(vs)

    def pct(names):
        act = [n for n in names if sum(st[n]["days"].get(d, {}).get("rides", 0) for d in pd_ + po_) > 0]
        a, b = gm(act, pd_), gm(act, po_)
        return round(100.0 * (b - a) / a, 2)

    return round(pct([n for n, s in st.items() if inCBD(s)]) - pct([n for n, s in st.items() if not inCBD(s)]), 2)


ev = pct_did(
    load(["202411", "202412", "202501", "202502"]),
    (date(2024, 11, 4), date(2025, 1, 3)),
    (date(2025, 1, 6), date(2025, 2, 14)),
    [(date(2024, 11, 28), date(2024, 11, 29)), (date(2024, 12, 22), date(2025, 1, 1))],
)
yo = pct_did(
    load(["202311", "202312", "202401", "202402"]),
    (date(2023, 11, 4), date(2024, 1, 3)),
    (date(2024, 1, 6), date(2024, 2, 14)),
    [(date(2023, 11, 23), date(2023, 11, 24)), (date(2023, 12, 22), date(2024, 1, 1))],
)
out = json.load(open("results/e2_congestion_2025_did.json"))
assert ev == out["headline_all_days"]["pct_did_vs_all_outside"], (ev,)
assert yo == out["yoy_reference"]["headline_all_days"]["pct_did_vs_all_outside"], (yo,)
print("E2 check PASS event", ev, "yoy", yo)
