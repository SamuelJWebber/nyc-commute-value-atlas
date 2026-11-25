"""Weekend-closure DiD: 2025 north-segment G closures (proxy-treatment, exploratory).

Cohort: Jul 26, Aug 2, Aug 9, Aug 16 2025 weekends - the 4 detected weekends in
Jun-Sep 2025 closing the same 6 G-only stops on the Court Sq-Bedford-Nostrand
segment: 21 St, Greenpoint Av, Nassau Av, Broadway, Flushing Av,
Myrtle-Willoughby Avs (per results/g_closure_detection.json; coordinates in
data/g_stops.json verify these are exactly the stops between Court Sq and
Bedford-Nostrand Avs; Metropolitan Av is excluded BY DESIGN because it is
L-shared and the G-only ridership detector cannot see its closure).
Treatment timing comes ONLY from subway-side data (MTA ridership detector
output); Citi Bike outcomes never define treatment (endogeneity guard).

Design:
- Window: 2025-06-01..2025-09-30 (122 days), station-day panel.
- Treated: bike stations within 250m of any of the 6 closed subway complexes.
- Controls: bike stations >1000m from EVERY G stop (spillover buffer 250-1000m
  excluded). Station classification rebuilt from 2025 panels (coords = modal
  observed); stations first active after window start dropped.
- Spec: log1p(rides) ~ treated x closure_day + treated x other_weekend_day
  + station FE + date FE. The two dummies are mutually exclusive, so each
  coefficient's baseline is treated-station WEEKDAYS. Date FE absorb ALL
  citywide daily shocks (weather, weekdays, holidays), so no weather regressor
  is added - it would be perfectly collinear (verified numerically on the 2024
  spec, residual norm 5.5e-14).
- CONTRAST (design-corrected, chosen after initial model review - NOT
  pre-declared): closure increment relative to an ordinary weekend at the same
  stations = b_closure - b_other_weekend, SE from the joint covariance matrix.
  b_other_weekend is simultaneously the weekend placebo: nonzero means treated
  stations differ on weekends generally.
- SEs clustered by station throughout; 95% CI ranges reported (an interval
  covering zero is a precision statement, never proof of no effect).
LABELS: proxy-treatment (ridership-detector weekends, not official pages),
exploratory, descriptive weather context attached separately.
"""
import json, math, sys
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
COHORTS = {
    "north_julaug2025": dict(
        months=["202506", "202507", "202508", "202509"],
        window=(date(2025, 6, 1), date(2025, 9, 30)),
        sats=[date(2025, 7, 26), date(2025, 8, 2), date(2025, 8, 9), date(2025, 8, 16)],
        stops=["21 St", "Greenpoint Av", "Broadway", "Flushing Av", "Nassau Av",
               "Myrtle-Willoughby Avs"]),
    "north_oct2025": dict(
        months=["202509", "202510", "202511"],
        window=(date(2025, 9, 1), date(2025, 11, 30)),
        sats=[date(2025, 10, 11)],
        stops=["21 St", "Greenpoint Av", "Broadway", "Flushing Av", "Nassau Av",
               "Myrtle-Willoughby Avs"]),
    "north_jun2025_partial": dict(
        months=["202506", "202507"],
        window=(date(2025, 6, 1), date(2025, 7, 20)),
        sats=[date(2025, 6, 14)],
        stops=["21 St", "Greenpoint Av"]),
    "north_dec2025": dict(
        months=["202511", "202512", "202601"],
        window=(date(2025, 11, 1), date(2026, 1, 31)),
        sats=[date(2025, 12, 13), date(2025, 12, 20)],
        stops=["21 St", "Greenpoint Av", "Broadway", "Flushing Av", "Nassau Av",
               "Myrtle-Willoughby Avs"]),
    "clintonhill_febmar2025": dict(
        months=["202501", "202502", "202503", "202504"],
        window=(date(2025, 1, 1), date(2025, 4, 30)),
        sats=[date(2025, 2, 15), date(2025, 3, 29)],
        stops=["Classon Av", "Clinton-Washington Avs", "Fulton St"]),
}
# Closed sets per cohort verified against results/g_closure_detection.json
# (g_stops.json naming, no " (G)" suffix).
RADIUS = 250
BUFFER = 1000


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


def load_universe(MONTHS):
    uni = {}
    panels = {}
    for m in MONTHS:
        d = json.load(open(ROOT / f"results/station_day_{m}.json"))
        for name, info in d["stations"].items():
            u = uni.setdefault(name, {"lat": info["lat"], "lng": info["lng"],
                                      "first": info["first_active"]})
            u["first"] = min(u["first"], info["first_active"])
            panels.setdefault(name, {}).update(info["days"])
    return uni, panels


def classify(uni, CLOSED_STOPS):
    g = json.load(open(ROOT / "data/g_stops.json"))["stops"]
    out = {}
    for name, u in uni.items():
        dists = sorted((hav(u["lat"], u["lng"], s["lat"], s["lon"]), s["name"])
                       for s in g.values())
        dmin, near = dists[0]
        closed_hits = [dd for dd, nm in dists
                       if nm in CLOSED_STOPS and dd <= RADIUS]
        if closed_hits:
            role = "treated"
        elif dmin <= BUFFER:
            role = "buffer"
        else:
            role = "external_control"
        out[name] = {"role": role, "nearest_g": near, "dist_m": round(dmin, 1)}
    return out


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "north_julaug2025"
    cfg = COHORTS[name]
    MONTHS = cfg["months"]
    W0, W1 = cfg["window"]
    CLOSURE_SATS = cfg["sats"]
    CLOSED_STOPS = cfg["stops"]
    uni, panels = load_universe(MONTHS)
    cls = classify(uni, CLOSED_STOPS)
    closure_days = set()
    for sat in CLOSURE_SATS:
        closure_days.add(sat)
        closure_days.add(sat + timedelta(days=1))
    days = list(daterange(W0, W1))
    weekend_days = {d for d in days if d.weekday() in (5, 6)}
    placebo_days = weekend_days - closure_days

    names = [n for n, c in cls.items()
             if c["role"] in ("treated", "external_control")
             and n in panels and uni[n]["first"] <= W0.isoformat()]
    treated = {n for n in names if cls[n]["role"] == "treated"}
    st_id = {n: i for i, n in enumerate(names)}
    dt_id = {d: i for i, d in enumerate(days)}
    Y, X, sti, dti = [], [], [], []
    for n in names:
        for d in days:
            agg = panels[n].get(d.isoformat())
            y = math.log1p(agg["rides"]) if agg else 0.0
            t = 1.0 if n in treated else 0.0
            Y.append(y)
            X.append([t if d in closure_days else 0.0,
                      t if d in placebo_days else 0.0])
            sti.append(st_id[n])
            dti.append(dt_id[d])
    Y = np.array(Y); X = np.array(X); sti = np.array(sti); dti = np.array(dti)

    # within-transform: partial out station and date FE (alternating projections)
    n_st, n_dt = len(names), len(days)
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
    se = np.sqrt(np.maximum(np.diag(V), 0))
    # pre-declared contrast: closure increment vs ordinary weekend
    contrast = float(beta[0] - beta[1])
    contrast_se = float(math.sqrt(max(V[0, 0] + V[1, 1] - 2 * V[0, 1], 0)))

    treated_list = sorted(
        ({"station": n, "nearest_g": cls[n]["nearest_g"], "dist_m": cls[n]["dist_m"]}
         for n in treated),
        key=lambda t: t["dist_m"])
    out = {
        "cohort": name,
        "design": __doc__.split("LABELS:")[0],
        "labels": ["proxy-treatment", "exploratory"],
        "treated_stations": treated_list,
        "window": [str(W0), str(W1)],
        "closure_days": sorted(str(d) for d in closure_days),
        "n_stations": len(names), "n_treated": len(treated),
        "n_controls": len(names) - len(treated),
        "n_rows": len(Y),
        "closure_vs_weekday_coef": round(float(beta[0]), 4),
        "closure_vs_weekday_se": round(float(se[0]), 4),
        "closure_vs_weekday_ci95": [round(float(beta[0] - 1.96 * se[0]), 4),
                                   round(float(beta[0] + 1.96 * se[0]), 4)],
        "other_weekend_vs_weekday_coef_placebo": round(float(beta[1]), 4),
        "other_weekend_se": round(float(se[1]), 4),
        "other_weekend_ci95": [round(float(beta[1] - 1.96 * se[1]), 4),
                               round(float(beta[1] + 1.96 * se[1]), 4)],
        "contrast_closure_vs_ordinary_weekend_design_corrected": round(contrast, 4),
        "contrast_se": round(contrast_se, 4),
        "contrast_ci95": [round(contrast - 1.96 * contrast_se, 4),
                          round(contrast + 1.96 * contrast_se, 4)],
        "contrast_approx_pct": round((math.exp(contrast) - 1) * 100, 1),
    }
    dest = ROOT / f"results/g_weekend_{name}_did.json"
    json.dump(out, open(dest, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
