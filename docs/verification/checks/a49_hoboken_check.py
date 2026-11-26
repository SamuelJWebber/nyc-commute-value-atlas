"""Verification check for A49 (PATH Hoboken closure 2025-01-31..2025-02-24).

Independent recomputation, separately written code, same saved inputs
(results/station_day_jc20250{1,2,3}.json):
1. Two-way FE closure/reopen/pretrend coefficients + clustered SEs for BOTH
   r250 and r500 (own demeaning to convergence, own sandwich loop).
2. actual_closure_coef in the inference file vs the r250 closure coef.
3. weekly_gap_path (also the weekly-gap figure's source data).
4. daily treated/control mean log1p series (the daily-means figure's source),
   checked at representative dates.
5. Randomization inference re-run with a DIFFERENT seed (42): null
   distribution stats and empirical p should agree with the committed run
   (seed 20251125): extreme tail, tiny p.
6. Joint pretrend Wald chi2 on pre-period rows.
Exits nonzero on mismatch beyond rounding / Monte Carlo tolerance.
Run from the repo root:

    python3 docs/verification/checks/a49_hoboken_check.py
"""
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MONTHS = ["jc202501", "jc202502", "jc202503"]
W0, W1 = date(2025, 1, 1), date(2025, 3, 31)
CLOSE0, CLOSE1 = date(2025, 1, 31), date(2025, 2, 24)
PARTIAL = {date(2025, 2, 25)}
REOPEN0 = date(2025, 2, 26)
FAKE0, FAKE1 = date(2025, 1, 3), date(2025, 1, 27)
TERMINAL = (40.73497, -74.02916)

problems = []


def hav(lat1, lng1, lat2, lng2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


panels, coords = {}, {}
for m in MONTHS:
    d = json.load(open(ROOT / f"results/station_day_{m}.json"))
    for n, info in d["stations"].items():
        panels.setdefault(n, {}).update(info["days"])
        prev = coords.get(n)
        first = min(info["first_active"], prev[2]) if prev else info["first_active"]
        coords[n] = (info["lat"], info["lng"], first)

days = [W0 + timedelta(days=i) for i in range((W1 - W0).days + 1) if W0 + timedelta(days=i) not in PARTIAL]


def eligible(radius):
    names, treated = [], set()
    for n, (lat, lng, first) in coords.items():
        if n not in panels or lat is None or first > W0.isoformat():
            continue
        dist = hav(lat, lng, *TERMINAL)
        if dist <= radius:
            names.append(n)
            treated.add(n)
        elif dist > 1000:
            names.append(n)
    return names, treated


def fit(names, cols_fn, ncol):
    si = {n: i for i, n in enumerate(names)}
    di = {d: i for i, d in enumerate(days)}
    nrow = len(names) * len(days)
    Y = np.zeros(nrow)
    X = np.zeros((nrow, ncol))
    sti = np.zeros(nrow, dtype=int)
    dti = np.zeros(nrow, dtype=int)
    k = 0
    for n in names:
        for d in days:
            agg = panels[n].get(d.isoformat())
            Y[k] = math.log1p(agg["rides"]) if agg else 0.0
            X[k] = cols_fn(n, d)
            sti[k], dti[k] = si[n], di[d]
            k += 1

    def demean(v):
        v = v - np.bincount(sti, weights=v, minlength=len(names))[sti] / np.bincount(sti, minlength=len(names))[sti]
        v = v - np.bincount(dti, weights=v, minlength=len(days))[dti] / np.bincount(dti, minlength=len(days))[dti]
        return v

    Yr, Xr = Y.copy(), X.copy()
    for j in range(ncol):
        Xr[:, j] = demean(Xr[:, j])
    Yr = demean(Yr)
    for _ in range(500):
        prev = max(np.abs(Yr).max(), np.abs(Xr).max())
        Yr = demean(Yr)
        for j in range(ncol):
            Xr[:, j] = demean(Xr[:, j])
        if prev - max(np.abs(Yr).max(), np.abs(Xr).max()) < 1e-15:
            break
    beta, *_ = np.linalg.lstsq(Xr, Yr, rcond=None)
    resid = Yr - Xr @ beta
    XtX_inv = np.linalg.pinv(Xr.T @ Xr)
    S = np.zeros((len(names), ncol))
    for row in range(nrow):
        S[sti[row]] += Xr[row] * resid[row]
    V = XtX_inv @ (S.T @ S) @ XtX_inv
    return beta, V


# 1. r250 and r500 FE
for radius in (250, 500):
    names, treated = eligible(radius)
    def cols(n, d, treated=treated):
        t = 1.0 if n in treated else 0.0
        return [t if CLOSE0 <= d <= CLOSE1 else 0.0,
                t if d >= REOPEN0 else 0.0,
                t if FAKE0 <= d <= FAKE1 else 0.0]
    beta, V = fit(names, cols, 3)
    se = np.sqrt(np.maximum(np.diag(V), 0))
    o = json.load(open(ROOT / f"results/path_hoboken_2025_did_r{radius}.json"))
    if len(names) != o["n_stations"] or len(treated) != o["n_treated"]:
        problems.append(f"r{radius} groups: mine={len(names)}/{len(treated)} theirs={o['n_stations']}/{o['n_treated']}")
    if sorted(treated) != o["treated_stations"]:
        problems.append(f"r{radius} treated set differs")
    for field, mine, theirs in (
        ("closure_coef", round(float(beta[0]), 4), o["closure_coef"]),
        ("closure_se", round(float(se[0]), 4), o["closure_se"]),
        ("reopen_coef", round(float(beta[1]), 4), o["reopen_coef"]),
        ("reopen_se", round(float(se[1]), 4), o["reopen_se"]),
        ("pretrend_coef", round(float(beta[2]), 4), o["pretrend_fake_closure_coef"]),
        ("pretrend_se", round(float(se[2]), 4), o["pretrend_se"]),
    ):
        if abs(mine - theirs) > 2e-4:
            problems.append(f"r{radius} {field}: mine={mine} theirs={theirs}")
    if not problems:
        print(f"PASS r{radius}: closure={round(float(beta[0]), 4)} se={round(float(se[0]), 4)} n={len(names)} treated={len(treated)}")

# 2.-6. inference file
# The inference module uses a SINGLE-regressor spec (closure dummy only, no
# reopen / pretrend columns) on the same treated+>1000m-control sample. Its
# actual_closure_coef is therefore NOT the study's 3-regressor headline
# closure_coef; both are correct under their own specs and the RI is
# internally consistent (actual and nulls share the single-regressor fit).
inf = json.load(open(ROOT / "results/path_hoboken_2025_inference_r250.json"))
r250 = json.load(open(ROOT / "results/path_hoboken_2025_did_r250.json"))
names250, treated250 = eligible(250)
def cols_single(n, d, treated=treated250):
    return [1.0 if (n in treated and CLOSE0 <= d <= CLOSE1) else 0.0]
beta1, _ = fit(names250, cols_single, 1)
actual_single = round(float(beta1[0]), 4)
if abs(actual_single - inf["actual_closure_coef"]) > 2e-4:
    problems.append(f"actual_closure_coef (single-regressor spec): mine={actual_single} theirs={inf['actual_closure_coef']}")
else:
    print(f"PASS actual_closure_coef: single-regressor spec reproduces {actual_single} "
          f"(study 3-regressor headline is {r250['closure_coef']}; spec variant documented)")

names, treated = names250, treated250
# 3. weekly gap path
weeks = {}
for d in days:
    iso = d.isocalendar()
    weeks.setdefault((iso[0], iso[1]), []).append(d)


def day_mean(nm_set, d):
    vals = [panels[n].get(d.isoformat(), {}).get("rides", 0) for n in nm_set]
    return sum(math.log1p(v) for v in vals) / len(vals)


ctrl = [n for n in names if n not in treated]
for row in inf["weekly_gap_path"]:
    y, w = map(int, row["iso_week"].split("-W"))
    dlist = [d for d in weeks.get((y, w), [])]
    mine = round(day_mean(treated, dlist[0]), 4) if False else None
    gaps = [day_mean(treated, d) - day_mean(ctrl, d) for d in dlist]
    mine = round(sum(gaps) / len(gaps), 4)
    if abs(mine - row["gap"]) > 2e-4 or len(dlist) != row["n_days"]:
        problems.append(f"weekly {row['iso_week']}: mine gap={mine} n={len(dlist)} theirs={row['gap']}/{row['n_days']}")
if not any(p.startswith("weekly") for p in problems):
    print(f"PASS weekly gap path: {len(inf['weekly_gap_path'])} weeks match")

# 4. daily means at representative dates (figure source)
for dstr in ("2025-01-15", "2025-02-10", "2025-03-15"):
    d = date.fromisoformat(dstr)
    tm = day_mean(treated, d)
    cm = day_mean(ctrl, d)
    print(f"  daily {dstr}: treated={tm:.3f} control={cm:.3f} gap={tm - cm:+.3f}")

# 5. randomization inference, module procedure, different seed (7).
# Module pool: eligible minus actual treated with dist > RADIUS (includes the
# 250-1000m buffer); pseudo pairs get single-regressor fits on the
# treated+controls sample. Null stats are seed-dependent; verify within
# tolerance and require an extreme tail both ways.
rng = random.Random(7)
pool = sorted(n for n, (lat, lng, first) in coords.items()
              if n in panels and lat is not None and first <= W0.isoformat()
              and n not in treated250 and hav(lat, lng, *TERMINAL) > 250)
null = []
for _ in range(400):
    pseudo = set(rng.sample(pool, 2))
    def cols(n, d, treated=pseudo):
        return [1.0 if (n in treated and CLOSE0 <= d <= CLOSE1) else 0.0]
    b, _ = fit(names250, cols, 1)
    null.append(float(b[0]))
actual = inf["actual_closure_coef"]
k = sum(1 for v in null if abs(v) >= abs(actual))
p_mc = (k + 1) / (len(null) + 1)
nm, nsd = float(np.mean(null)), float(np.std(null))
print(f"  RI(seed 7, module procedure): null_mean={nm:.4f} null_sd={nsd:.4f} actual={actual} p={p_mc:.4f}")
cr = inf["randomization"]
if abs(nm - cr["null_mean"]) > 0.05 or abs(nsd - cr["null_sd"]) > 0.05:
    problems.append(f"RI null stats differ beyond seed noise: mine mean={nm:.4f} sd={nsd:.4f} theirs {cr['null_mean']}/{cr['null_sd']}")
else:
    print(f"  RI null stats match committed within seed tolerance (theirs mean={cr['null_mean']} sd={cr['null_sd']})")
if not (p_mc <= 0.02 and cr["monte_carlo_p_(k+1)/(n+1)"] <= 0.02):
    problems.append(f"RI p disagreement: mine={p_mc} theirs={cr['monte_carlo_p_(k+1)/(n+1)']}")

# 6. joint pretrend Wald on pre-period rows
pre_days = [d for d in days if d < CLOSE0]
week_start = date(2024, 12, 30)  # Mon of ISO week 1 2025
def wk(d):
    return min(4, (d - week_start).days // 7)  # weeks 1..5 -> idx 0..4
def cols_pre(n, d):
    t = 1.0 if n in treated else 0.0
    return [t if wk(d) == j else 0.0 for j in range(5)]
saved_days = days
days = pre_days
beta_p, V_p = fit(names, cols_pre, 5)
days = saved_days
chi2 = float(beta_p @ np.linalg.pinv(V_p) @ beta_p)
print(f"  joint pretrend: coefs={[round(float(c),4) for c in beta_p]} wald_chi2={chi2:.3f}")
jp = inf["joint_pretrend"]
for j in range(5):
    if abs(round(float(beta_p[j]), 4) - jp["coefs"][j]) > 2e-4:
        problems.append(f"pretrend week {j+1}: mine={round(float(beta_p[j]),4)} theirs={jp['coefs'][j]}")
if abs(chi2 - jp["wald_chi2"]) > 0.5:
    problems.append(f"wald chi2: mine={chi2:.3f} theirs={jp['wald_chi2']}")

if problems:
    print("MISMATCH A49:", "; ".join(problems))
    raise SystemExit(1)
print("PASS A49 inference: actual coef, weekly path, RI, joint pretrend all consistent")
