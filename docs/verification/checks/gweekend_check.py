"""Verification runs 1-5, 7-18 (g-weekend cohorts): independent headline check.

Re-derives every g_weekend_*_did.json headline number from the saved
station-day panels by separately written code: own haversine/GIS
classification, own two-way fixed-effects demeaning (iterate to convergence
instead of the module's fixed 25 sweeps), own cluster-sandwich accumulation.
The cohort design inputs (months, window, closure Saturdays, closed stops,
drop days, radii) are read from the study module's COHORTS config: those are
the study design, not its arithmetic. Exits nonzero on any mismatch beyond
the JSON's own rounding. Run from the repo root:

    python3 docs/verification/checks/gweekend_check.py [cohort ...]
"""
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from nyc_atlas.g_weekend_study import COHORTS, RADIUS, BUFFER  # design inputs only


def haversine_m(lat1, lng1, lat2, lng2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def check_cohort(name, cfg):
    months, (w0, w1), sats, stops = cfg["months"], cfg["window"], cfg["sats"], cfg["stops"]
    drop = set(cfg.get("drop_days", ()))

    # load panels and universe independently
    uni, days_by_station = {}, {}
    for m in months:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for nm, info in d["stations"].items():
            u = uni.setdefault(nm, {"lat": info["lat"], "lng": info["lng"], "first": info["first_active"]})
            u["first"] = min(u["first"], info["first_active"])
            days_by_station.setdefault(nm, {}).update(info["days"])

    # classify independently against data/g_stops.json
    gstops = json.load(open(ROOT / "data/g_stops.json"))["stops"]
    role = {}
    for nm, u in uni.items():
        ds = sorted((haversine_m(u["lat"], u["lng"], s["lat"], s["lon"]), s["name"]) for s in gstops.values())
        if any(dd <= RADIUS and sn in stops for dd, sn in ds):
            role[nm] = "treated"
        elif ds[0][0] <= BUFFER:
            role[nm] = "buffer"
        else:
            role[nm] = "external_control"

    closure = set()
    for s in sats:
        closure |= {s, s + timedelta(days=1)}
    days = [d for d in (w0 + timedelta(days=i) for i in range((w1 - w0).days + 1)) if d not in drop]
    wknd = {d for d in days if d.weekday() >= 5}
    placebo = wknd - closure

    names = [n for n in uni
             if role[n] != "buffer" and n in days_by_station and uni[n]["first"] <= w0.isoformat()]
    treated = {n for n in names if role[n] == "treated"}

    # long arrays
    si = {n: i for i, n in enumerate(names)}
    di = {d: i for i, d in enumerate(days)}
    Y = np.zeros(len(names) * len(days))
    X = np.zeros((len(Y), 2))
    sti = np.zeros(len(Y), dtype=int)
    dti = np.zeros(len(Y), dtype=int)
    k = 0
    for n in names:
        t = 1.0 if n in treated else 0.0
        for d in days:
            agg = days_by_station[n].get(d.isoformat())
            Y[k] = math.log1p(agg["rides"]) if agg else 0.0
            X[k, 0] = t if d in closure else 0.0
            X[k, 1] = t if d in placebo else 0.0
            sti[k], dti[k] = si[n], di[d]
            k += 1

    # independent two-way demeaning: alternate sweeps to convergence
    def demean(v):
        v = v - np.bincount(sti, weights=v, minlength=len(names))[sti] / np.bincount(sti, minlength=len(names))[sti]
        v = v - np.bincount(dti, weights=v, minlength=len(days))[dti] / np.bincount(dti, minlength=len(days))[dti]
        return v
    Yr = Y.copy()
    Xr = X.copy()
    for _ in range(500):
        prev_max = max(np.abs(Yr).max(), np.abs(Xr).max())
        Yr = demean(Yr)
        for j in range(2):
            Xr[:, j] = demean(Xr[:, j])
        if prev_max - max(np.abs(Yr).max(), np.abs(Xr).max()) < 1e-15:
            break

    beta, *_ = np.linalg.lstsq(Xr, Yr, rcond=None)
    resid = Yr - Xr @ beta
    XtX_inv = np.linalg.pinv(Xr.T @ Xr)
    # independent cluster accumulation (dict loop, not np.add.at)
    S = np.zeros((len(names), 2))
    for row in range(len(Yr)):
        S[sti[row]] += Xr[row] * resid[row]
    V = XtX_inv @ (S.T @ S) @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(V), 0))
    contrast = float(beta[0] - beta[1])
    cse = float(math.sqrt(max(V[0, 0] + V[1, 1] - 2 * V[0, 1], 0)))

    o = json.load(open(ROOT / f"results/g_weekend_{name}_did.json"))
    problems = []
    def cmp(field, mine, theirs, tol):
        if abs(mine - theirs) > tol:
            problems.append(f"{field}: mine={mine} theirs={theirs}")
    cmp("n_treated", len(treated), o["n_treated"], 0)
    cmp("n_controls", len(names) - len(treated), o["n_controls"], 0)
    cmp("n_rows", len(Y), o["n_rows"], 0)
    cmp("closure_coef", round(float(beta[0]), 4), o["closure_vs_weekday_coef"], 2e-4)
    cmp("closure_se", round(float(se[0]), 4), o["closure_vs_weekday_se"], 2e-4)
    cmp("placebo_coef", round(float(beta[1]), 4), o["other_weekend_vs_weekday_coef_placebo"], 2e-4)
    cmp("contrast", round(contrast, 4), o["contrast_closure_vs_ordinary_weekend_design_corrected"], 2e-4)
    cmp("contrast_se", round(cse, 4), o["contrast_se"], 2e-4)
    cmp("approx_pct", round((math.exp(contrast) - 1) * 100, 1), o["contrast_approx_pct"], 0.15)
    mine_t = sorted(t["station"] for t in o["treated_stations"])
    if sorted(treated) != mine_t:
        problems.append("treated station set differs")
    if sorted(str(d) for d in closure) != o["closure_days"]:
        problems.append("closure day set differs")
    return problems


def main():
    names = sys.argv[1:] or sorted(COHORTS)
    failed = 0
    for name in names:
        problems = check_cohort(name, COHORTS[name])
        if problems:
            failed += 1
            print(f"MISMATCH {name}: " + "; ".join(problems))
        else:
            print(f"PASS {name}")
    print(f"{len(names) - failed}/{len(names)} cohorts match")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
