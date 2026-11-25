"""Congestion-pricing PAUSE announcement (2024-06-05) - registry A48.

Design: CBD vs non-CBD DiD around the announcement date. The pause changed
EXPECTATIONS only (no physical toll before or after within our window: pricing
was announced, paused before ever starting, and started 2025-01-05), so the
prior is a near-zero physical ridership response; this doubles as a
method check (a large estimate here would indict the design, not the policy).
Treated = stations inside the congestion zone (Manhattan south of 60th St,
approximated lat < 40.7645, -74.02 < lng < -73.95); controls = all other
stations. Window May 1 - Oct 31 2024, log1p(rides), station FE + date FE
(date FE absorb citywide daily shocks incl. weather and E1 closures),
SEs clustered by station. Pretrend placebo: same spec with fake event date
2024-05-15, pre-period rows only.
"""
import json, math
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["202405", "202406", "202407", "202408", "202409", "202410"]
W0, W1 = date(2024, 5, 1), date(2024, 10, 31)
EVENT = date(2024, 6, 5)


def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def load():
    panels, coords = {}, {}
    for m in MONTHS:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for n, info in d["stations"].items():
            panels.setdefault(n, {}).update(info["days"])
            prev = coords.get(n)
            first = min(info["first_active"], prev[2]) if prev else info["first_active"]
            coords[n] = (info["lat"], info["lng"], first)
    return panels, coords


def run(panels, names, treated, days, event, pre_only=False):
    if pre_only:
        days = [d for d in days if d < EVENT]
    st_id = {n: i for i, n in enumerate(names)}
    dt_id = {d: i for i, d in enumerate(days)}
    Y, X, sti, dti = [], [], [], []
    for n in names:
        for d in days:
            agg = panels[n].get(d.isoformat())
            Y.append(math.log1p(agg["rides"]) if agg else 0.0)
            X.append([1.0 if (n in treated and d >= event) else 0.0])
            sti.append(st_id[n]); dti.append(dt_id[d])
    Y = np.array(Y); X = np.array(X); sti = np.array(sti); dti = np.array(dti)
    n_st, n_dt = len(names), len(days)
    Yr = Y - np.bincount(sti, weights=Y, minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    Xr = X.copy()
    Xr[:, 0] -= np.bincount(sti, weights=X[:, 0], minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    for _ in range(25):
        Yr -= np.bincount(dti, weights=Yr, minlength=n_dt)[dti] / np.bincount(dti, minlength=n_dt)[dti]
        Yr -= np.bincount(sti, weights=Yr, minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
        Xr[:, 0] -= np.bincount(dti, weights=Xr[:, 0], minlength=n_dt)[dti] / np.bincount(dti, minlength=n_dt)[dti]
        Xr[:, 0] -= np.bincount(sti, weights=Xr[:, 0], minlength=n_st)[sti] / np.bincount(sti, minlength=n_st)[sti]
    beta, *_ = np.linalg.lstsq(Xr, Yr, rcond=None)
    resid = Yr - Xr @ beta
    XtX_inv = np.linalg.pinv(Xr.T @ Xr)
    S = np.zeros((n_st, 1))
    np.add.at(S, sti, Xr * resid[:, None])
    V = XtX_inv @ (S.T @ S) @ XtX_inv
    return float(beta[0]), float(math.sqrt(max(V[0, 0], 0)))


def main():
    panels, coords = load()
    days = list(daterange(W0, W1))
    names, treated = [], set()
    for n, (lat, lng, first) in coords.items():
        if n not in panels or lat is None or first > W0.isoformat():
            continue
        names.append(n)
        if lat < 40.7645 and -74.02 < lng < -73.95:
            treated.add(n)
    b, se = run(panels, names, treated, days, EVENT)
    bp, sep = run(panels, names, treated, days, date(2024, 5, 15), pre_only=True)
    out = {
        "registry_id": "A48",
        "design": __doc__.split("Treated =")[0],
        "event": str(EVENT), "window": [str(W0), str(W1)],
        "n_stations": len(names), "n_treated_cbd": len(treated),
        "pause_coef": round(b, 4), "pause_se": round(se, 4),
        "pause_ci95": [round(b - 1.96 * se, 4), round(b + 1.96 * se, 4)],
        "pretrend_placebo_coef": round(bp, 4), "pretrend_placebo_se": round(sep, 4),
        "pretrend_placebo_ci95": [round(bp - 1.96 * sep, 4), round(bp + 1.96 * sep, 4)],
        "labels": ["exploratory", "expectations-only event; near-zero physical response expected; doubles as design check"],
    }
    json.dump(out, open(ROOT / "results/congestion_pause_2024_did.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
