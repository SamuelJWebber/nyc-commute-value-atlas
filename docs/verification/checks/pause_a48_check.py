"""Verification check for A48 (congestion-pricing PAUSE announcement, 2024-06-05).

Re-derives pause_coef/pause_se and the pretrend placebo from the saved
station-day panels (202405-202410) by separately written code: own two-way
fixed-effects demeaning (iterate to convergence, not the module's fixed 25
sweeps) and own cluster-sandwich loop. Design inputs (CBD box, window,
event date, fake event date) follow the registry design restated in the
module docstring. Exits nonzero on mismatch beyond JSON rounding.
Run from the repo root:

    python3 docs/verification/checks/pause_a48_check.py
"""
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MONTHS = ["202405", "202406", "202407", "202408", "202409", "202410"]
W0, W1 = date(2024, 5, 1), date(2024, 10, 31)
EVENT = date(2024, 6, 5)
FAKE = date(2024, 5, 15)


def estimate(panels, names, treated, days, event, pre_only):
    if pre_only:
        days = [d for d in days if d < EVENT]
    si = {n: i for i, n in enumerate(names)}
    di = {d: i for i, d in enumerate(days)}
    n = len(names) * len(days)
    Y = np.zeros(n)
    X = np.zeros(n)
    sti = np.zeros(n, dtype=int)
    dti = np.zeros(n, dtype=int)
    k = 0
    for nm in names:
        t = nm in treated
        for d in days:
            agg = panels[nm].get(d.isoformat())
            Y[k] = math.log1p(agg["rides"]) if agg else 0.0
            X[k] = 1.0 if (t and d >= event) else 0.0
            sti[k], dti[k] = si[nm], di[d]
            k += 1

    def demean(v):
        v = v - np.bincount(sti, weights=v, minlength=len(names))[sti] / np.bincount(sti, minlength=len(names))[sti]
        v = v - np.bincount(dti, weights=v, minlength=len(days))[dti] / np.bincount(dti, minlength=len(days))[dti]
        return v

    Yr, Xr = demean(Y.copy()), demean(X.copy())
    for _ in range(500):
        prev = max(np.abs(Yr).max(), np.abs(Xr).max())
        Yr, Xr = demean(Yr), demean(Xr)
        if prev - max(np.abs(Yr).max(), np.abs(Xr).max()) < 1e-15:
            break
    beta = float(np.linalg.lstsq(Xr.reshape(-1, 1), Yr, rcond=None)[0][0])
    resid = Yr - Xr * beta
    xtx_inv = 1.0 / float(Xr @ Xr)
    S = np.zeros(len(names))
    for row in range(len(Yr)):
        S[sti[row]] += Xr[row] * resid[row]
    meat = float(S @ S)
    V = xtx_inv * meat * xtx_inv
    return beta, math.sqrt(max(V, 0))


def main():
    panels, coords = {}, {}
    for m in MONTHS:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for nm, info in d["stations"].items():
            panels.setdefault(nm, {}).update(info["days"])
            prev = coords.get(nm)
            first = min(info["first_active"], prev[2]) if prev else info["first_active"]
            coords[nm] = (info["lat"], info["lng"], first)
    days = [W0 + timedelta(days=i) for i in range((W1 - W0).days + 1)]
    names, treated = [], set()
    for nm, (lat, lng, first) in coords.items():
        if nm not in panels or lat is None or first > W0.isoformat():
            continue
        names.append(nm)
        if lat < 40.7645 and -74.02 < lng < -73.95:
            treated.add(nm)

    b, se = estimate(panels, names, treated, days, EVENT, pre_only=False)
    bp, sep = estimate(panels, names, treated, days, FAKE, pre_only=True)

    o = json.load(open(ROOT / "results/congestion_pause_2024_did.json"))
    problems = []
    if len(names) != o["n_stations"]:
        problems.append(f"n_stations mine={len(names)} theirs={o['n_stations']}")
    if len(treated) != o["n_treated_cbd"]:
        problems.append(f"n_treated mine={len(treated)} theirs={o['n_treated_cbd']}")
    for field, mine, theirs in (
        ("pause_coef", round(b, 4), o["pause_coef"]),
        ("pause_se", round(se, 4), o["pause_se"]),
        ("placebo_coef", round(bp, 4), o["pretrend_placebo_coef"]),
        ("placebo_se", round(sep, 4), o["pretrend_placebo_se"]),
    ):
        if abs(mine - theirs) > 2e-4:
            problems.append(f"{field}: mine={mine} theirs={theirs}")
    if problems:
        print("MISMATCH A48:", "; ".join(problems))
        raise SystemExit(1)
    print(f"PASS A48: pause_coef={round(b, 4)} se={round(se, 4)} placebo={round(bp, 4)} se={round(sep, 4)} n={len(names)} treated={len(treated)}")


if __name__ == "__main__":
    main()
