"""PATH Hoboken Terminal closure (2025-01-30 23:59 -> 2025-02-25 05:00) - registry A49.

Corroborated window: panynj.gov press release + hobokennj.gov advisory.
Full closure days used for estimation: 2025-01-31..2025-02-24.
Partial days EXCLUDED: 2025-01-30 (closed 23:59, one minute - kept as normal),
2025-02-25 (service restored 05:00 - excluded as partial).
Reopen window: 2025-02-26..2025-03-31 (return-to-baseline check).
Pretrend placebo: fake 25-day closure 2025-01-03..2025-01-27 on pre-period rows.

Treated: Citi Bike stations within R of Hoboken Terminal (40.73497, -74.02916)
in the JC/Hoboken system files (JC-YYYYMM-citibike-tripdata; NYC files have no
NJ coverage - verified). Controls: other JC-system stations >1000m away
(same-city comparability; NO Manhattan spillover). Buffer 250/500-1000m excluded.
log1p(rides) ~ treated x closure + treated x reopen + station FE + date FE;
SEs clustered by station. Tiny treated cohort: uncertainty reported, no finding
claimed from CI alone.
"""
import json, math, sys
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["jc202501", "jc202502", "jc202503"]
W0, W1 = date(2025, 1, 1), date(2025, 3, 31)
CLOSE0, CLOSE1 = date(2025, 1, 31), date(2025, 2, 24)
PARTIAL = {date(2025, 2, 25)}
REOPEN0 = date(2025, 2, 26)
FAKE0, FAKE1 = date(2025, 1, 3), date(2025, 1, 27)
TERMINAL = (40.73497, -74.02916)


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


def fit(Y, X, sti, dti, n_st, n_dt):
    Y = np.array(Y); X = np.array(X); sti = np.array(sti); dti = np.array(dti)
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
    return beta, np.sqrt(np.maximum(np.diag(V), 0))


def main():
    radius = int(sys.argv[1]) if len(sys.argv) > 1 else 250
    panels, coords = {}, {}
    for m in MONTHS:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for n, info in d["stations"].items():
            panels.setdefault(n, {}).update(info["days"])
            prev = coords.get(n)
            first = min(info["first_active"], prev[2]) if prev else info["first_active"]
            coords[n] = (info["lat"], info["lng"], first)
    days = [d for d in daterange(W0, W1) if d not in PARTIAL]
    names, treated = [], set()
    for n, (lat, lng, first) in coords.items():
        if n not in panels or lat is None or first > W0.isoformat():
            continue
        dist = hav(lat, lng, *TERMINAL)
        if dist <= radius:
            names.append(n); treated.add(n)
        elif dist > 1000:
            names.append(n)
    st_id = {n: i for i, n in enumerate(names)}
    dt_id = {d: i for i, d in enumerate(days)}
    Y, X, sti, dti = [], [], [], []
    for n in names:
        for d in days:
            agg = panels[n].get(d.isoformat())
            Y.append(math.log1p(agg["rides"]) if agg else 0.0)
            t = 1.0 if n in treated else 0.0
            X.append([t if CLOSE0 <= d <= CLOSE1 else 0.0,
                      t if d >= REOPEN0 else 0.0,
                      t if FAKE0 <= d <= FAKE1 else 0.0])
            sti.append(st_id[n]); dti.append(dt_id[d])
    beta, se = fit(Y, X, sti, dti, len(names), len(days))
    out = {
        "registry_id": "A49", "radius_m": radius,
        "design": __doc__.split("Treated:")[0],
        "n_stations": len(names), "n_treated": len(treated),
        "treated_stations": sorted(treated),
        "closure_days": [str(CLOSE0), str(CLOSE1)],
        "closure_coef": round(float(beta[0]), 4), "closure_se": round(float(se[0]), 4),
        "closure_ci95": [round(float(beta[0] - 1.96 * se[0]), 4), round(float(beta[0] + 1.96 * se[0]), 4)],
        "reopen_coef": round(float(beta[1]), 4), "reopen_se": round(float(se[1]), 4),
        "pretrend_fake_closure_coef": round(float(beta[2]), 4), "pretrend_se": round(float(se[2]), 4),
        "pretrend_ci95": [round(float(beta[2] - 1.96 * se[2]), 4), round(float(beta[2] + 1.96 * se[2]), 4)],
        "labels": ["exploratory", "official-window corroborated", "tiny treated cohort"],
    }
    dest = ROOT / f"results/path_hoboken_2025_did_r{radius}.json"
    json.dump(out, open(dest, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
