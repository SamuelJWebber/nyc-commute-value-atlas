"""Few-treated-cluster inference for A49 (PATH Hoboken), r250.

The station-clustered SE on a 2-treated-station design can severely understate
uncertainty. Three complements:
1. RANDOMIZATION INFERENCE: reassign treated status to random station pairs
   from the eligible pool (all JC-system stations, controls still >1000m),
   refit, and compare the actual pair's closure coefficient to the null
   distribution (two-sided share of |pseudo| >= |actual|).
2. WEEKLY EVENT PATH: weekly treated-minus-control gap in mean log1p(rides),
   saved for plotting; no test, shows the shape over time.
3. JOINT PRETREND TEST: on pre-period rows, treated x week-of-January dummies
   (weeks 1-4), Wald chi2 with the station-clustered covariance.

Dock availability during the closure is VERIFIED: the Kaggle GBFS archive's
citi_bike_stations_2025.parquet (downloaded 2026-11-25 after the initial
coverage check wrongly treated not-held as unavailable) covers all of 2025.
Both terminal stations polled continuously through the closure, stayed
installed/renting, and averaged 10-12 bikes available. NOTE the randomization
output is an empirical placebo rank, not a randomized causal test: validity
depends on exchangeability of pseudo pairs with the terminal pair. Monte
Carlo p reported as (k+1)/(n+1). The joint pretrend Wald test is fragile
with 2 treated clusters.
Balanced-risk-set check (separate output): both terminal stations have ride
records on every day in all three periods, so the drop is not a missing-feed
artifact.
"""
import json, math, sys, random
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["jc202501", "jc202502", "jc202503"]
W0, W1 = date(2025, 1, 1), date(2025, 3, 31)
CLOSE0, CLOSE1 = date(2025, 1, 31), date(2025, 2, 24)
PARTIAL = {date(2025, 2, 25)}
TERMINAL = (40.73497, -74.02916)
RADIUS = 250
N_NULL = 400
SEED = 20251125


def hav(a, b, c, d):
    R = 6371000.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def fit1(Y, X, sti, dti, n_st, n_dt, k):
    """Fit and return beta[:k], cluster V[:k,:k]."""
    Y = np.asarray(Y); X = np.asarray(X)
    sti = np.asarray(sti); dti = np.asarray(dti)
    Yr = Y - np.bincount(sti, weights=Y, minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    Xr = X.copy()
    for j in range(X.shape[1]):
        Xr[:, j] -= np.bincount(sti, weights=X[:, j], minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    for _ in range(25):
        Yr -= np.bincount(dti, weights=Yr, minlength=n_dt)[dti] / np.bincount(dti, minlength=n_dt)[dti]
        Yr -= np.bincount(sti, weights=Yr, minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
        for j in range(X.shape[1]):
            Xr[:, j] -= np.bincount(dti, weights=Xr[:, j], minlength=n_dt)[dti] / np.bincount(dti, minlength=n_dt)[dti]
            Xr[:, j] -= np.bincount(sti, weights=Xr[:, j], minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    beta, *_ = np.linalg.lstsq(Xr, Yr, rcond=None)
    resid = Yr - Xr @ beta
    XtX_inv = np.linalg.pinv(Xr.T @ Xr)
    S = np.zeros((n_st, X.shape[1]))
    np.add.at(S, sti, Xr * resid[:, None])
    V = XtX_inv @ (S.T @ S) @ XtX_inv
    return beta[:k], V[:k, :k]


def main():
    panels, coords = {}, {}
    for m in MONTHS:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for n, info in d["stations"].items():
            panels.setdefault(n, {}).update(info["days"])
            prev = coords.get(n)
            first = min(info["first_active"], prev[2]) if prev else info["first_active"]
            coords[n] = (info["lat"], info["lng"], first)
    days = [d for d in daterange(W0, W1) if d not in PARTIAL]
    eligible, actual_treated = [], set()
    dists = {}
    for n, (lat, lng, first) in coords.items():
        if n not in panels or lat is None or first > W0.isoformat():
            continue
        dist = hav(lat, lng, *TERMINAL)
        dists[n] = dist
        if dist <= RADIUS:
            actual_treated.add(n)
        eligible.append(n)
    controls = [n for n in eligible if dists[n] > 1000]
    pool = [n for n in eligible if n not in actual_treated and dists[n] > RADIUS]

    def build(treated_set, names):
        st_id = {n: i for i, n in enumerate(names)}
        dt_id = {d: i for i, d in enumerate(days)}
        Y, X, sti, dti = [], [], [], []
        for n in names:
            for d in days:
                agg = panels[n].get(d.isoformat())
                Y.append(math.log1p(agg["rides"]) if agg else 0.0)
                X.append([1.0 if (n in treated_set and CLOSE0 <= d <= CLOSE1) else 0.0])
                sti.append(st_id[n]); dti.append(dt_id[d])
        return Y, X, sti, dti

    names = sorted(actual_treated) + controls
    Y, X, sti, dti = build(actual_treated, names)
    b_actual, _ = fit1(Y, X, sti, dti, len(names), len(days), 1)
    actual = float(b_actual[0])

    rng = random.Random(SEED)
    null = []
    for _ in range(N_NULL):
        pseudo = set(rng.sample(pool, len(actual_treated)))
        Yp, Xp, sp, dp_ = build(pseudo, names)
        bp, _ = fit1(Yp, Xp, sp, dp_, len(names), len(days), 1)
        null.append(float(bp[0]))
    null = np.array(null)
    p_two = float(np.mean(np.abs(null) >= abs(actual)))

    # weekly event path: treated vs controls mean log1p gap by ISO week
    weekly = {}
    for d in days:
        wk = d.isocalendar()[:2]
        t_vals, c_vals = [], []
        for n in sorted(actual_treated):
            agg = panels[n].get(d.isoformat())
            t_vals.append(math.log1p(agg["rides"]) if agg else 0.0)
        for n in controls:
            agg = panels[n].get(d.isoformat())
            c_vals.append(math.log1p(agg["rides"]) if agg else 0.0)
        a = weekly.setdefault(wk, [[], []])
        a[0].append(np.mean(t_vals)); a[1].append(np.mean(c_vals))
    path = [{"iso_week": f"{y}-W{w:02d}",
             "gap": round(float(np.mean(v[0]) - np.mean(v[1])), 4),
             "n_days": len(v[0])} for (y, w), v in sorted(weekly.items())]

    # joint pretrend test: pre-period rows, treated x Jan week dummies
    pre_days = [d for d in days if d < CLOSE0]
    weeks = sorted({(d.isocalendar()[1]) for d in pre_days})
    st_id = {n: i for i, n in enumerate(names)}
    dt_id = {d: i for i, d in enumerate(pre_days)}
    Y, X, sti, dti = [], [], [], []
    for n in names:
        for d in pre_days:
            agg = panels[n].get(d.isoformat())
            Y.append(math.log1p(agg["rides"]) if agg else 0.0)
            X.append([1.0 if (n in actual_treated and d.isocalendar()[1] == w) else 0.0
                      for w in weeks])
            sti.append(st_id[n]); dti.append(dt_id[d])
    b_pre, V_pre = fit1(Y, X, sti, dti, len(names), len(pre_days), len(weeks))
    b_pre = np.array(b_pre)
    chi2 = float(b_pre @ np.linalg.pinv(V_pre) @ b_pre)
    from math import erf, sqrt as sq
    # chi2 survival for df=k via Wilson-Hilferty approx is overkill; report chi2 and df.
    out = {
        "registry_id": "A49", "radius_m": RADIUS,
        "actual_closure_coef": round(actual, 4),
        "randomization": {"n_null": N_NULL, "seed": SEED,
                          "null_mean": round(float(null.mean()), 4),
                          "null_sd": round(float(null.std()), 4),
                          "null_min": round(float(null.min()), 4),
                          "null_max": round(float(null.max()), 4),
                          "monte_carlo_p_(k+1)/(n+1)": round((np.mean(np.abs(null) >= abs(actual))*N_NULL+1)/(N_NULL+1), 4),
                          "interpretation": "Empirical placebo rank, not a randomized causal test: validity depends on exchangeability of sampled pseudo pairs with the terminal pair, which random sampling does not guarantee. Reported as (k+1)/(n+1) Monte Carlo p."},
        "weekly_gap_path": path,
        "joint_pretrend": {"weeks": weeks, "coefs": [round(float(x), 4) for x in b_pre],
                           "wald_chi2": round(chi2, 3), "df": len(weeks),
                           "note": "no p-value transform shipped; chi2/df reported for review"},
        "dock_availability": "verified from Kaggle 2025 GBFS file; see docs/kaggle-data-manifest.md",
        "labels": ["exploratory", "few-treated-cluster inference", "2 treated stations", "supply verified via Kaggle 2025 GBFS"],
    }
    dest = ROOT / "results/path_hoboken_2025_inference_r250.json"
    json.dump(out, open(dest, "w"), indent=1)
    print(json.dumps(out["randomization"], indent=1))
    print("chi2", round(chi2, 3), "df", len(weeks))
    for r in path: print(r)


if __name__ == "__main__":
    main()
