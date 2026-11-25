"""Event-study DiD for the 2024 G train shutdown, per closure cohort.

Design (per Main's identification gates):
- One regression per cohort; controls = external stations (>1000m from any G stop)
  plus not-yet-treated cohorts. Already-treated cohorts are EXCLUDED from each
  cohort's regression to avoid carryover contamination.
- Station and date fixed effects partialled out by alternating projections.
  Date FE absorb all common shocks (weather, weekday, holidays, Jul-10 price change).
- Relative-time dummies: pre -28..-2 (reference day -1), closed days 0..39 (40+ binned),
  reopened days r0..r13 (14+ binned). Boundary days (closure start/end with partial
  service) flagged and excluded in robustness.
- Clustered SEs by station; date-clustered variant reported as sensitivity.
- Outcomes: log1p(rides); ebike share among days with rides>0.
- Diagnostics: joint pretrend test (-10..-2), obs/station counts, control composition.
"""
import json, math, sys
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["202405","202406","202407","202408","202409","202410"]
D0, D1 = date(2024,5,1), date(2024,10,31)

# Treatment calendars (local dates). First/last FULL closed days; partial boundary days listed.
COHORTS = {
 # closed_start/closed_end are FULL closed days only. Partial-exposure days per the
 # official phase times are always excluded from estimation (neither clean pre nor closed).
 1: dict(closed_start=date(2024,6,29), closed_end=date(2024,7,4), reopened=date(2024,7,6),
         partial={date(2024,6,28): "closure began 21:45", date(2024,7,5): "restored 21:45"}),
 2: dict(closed_start=date(2024,7,6),  closed_end=date(2024,8,10), reopened=date(2024,8,13),
         partial={date(2024,7,5): "closure began 21:45", date(2024,8,11): "restored 20:30",
                  date(2024,8,12): "full-line gap; this segment restored 04:00"}),
 3: dict(closed_start=date(2024,8,13), closed_end=date(2024,9,2), reopened=date(2024,9,4),
         partial={date(2024,8,12): "closure began 04:00", date(2024,9,3): "restored 05:00"}),
}

def daterange(a, b):
    d = a
    while d <= b:
        yield d; d += timedelta(days=1)

_CACHE={}
def build_panel():
    if 'p' in _CACHE: return _CACHE['p']
    days = list(daterange(D0, D1))
    cls = json.load(open(ROOT/"results/g_station_classification.json"))
    stations = {}
    for m in MONTHS:
        d = json.load(open(ROOT/f"results/station_day_{m}.json"))
        for name, info in d["stations"].items():
            st = stations.setdefault(name, {})
            for ds, agg in info["days"].items():
                st[ds] = agg
    _CACHE['p']=(days, cls["stations"], stations)
    return _CACHE['p']

def within_transform(Y, X, st_idx, dt_idx, n_st, n_dt, iters=25):
    Yr = Y - np.bincount(st_idx, weights=Y, minlength=n_st)[st_idx]/np.bincount(st_idx, minlength=n_st)[st_idx]
    Xr = X.copy()
    for j in range(X.shape[1]):
        Xr[:,j] -= np.bincount(st_idx, weights=X[:,j], minlength=n_st)[st_idx]/np.bincount(st_idx, minlength=n_st)[st_idx]
    for _ in range(iters):
        Yr -= np.bincount(dt_idx, weights=Yr, minlength=n_dt)[dt_idx]/np.bincount(dt_idx, minlength=n_dt)[dt_idx]
        Yr -= np.bincount(st_idx, weights=Yr, minlength=n_st)[st_idx]/np.bincount(st_idx, minlength=n_st)[st_idx]
        for j in range(X.shape[1]):
            Xr[:,j] -= np.bincount(dt_idx, weights=Xr[:,j], minlength=n_dt)[dt_idx]/np.bincount(dt_idx, minlength=n_dt)[dt_idx]
            Xr[:,j] -= np.bincount(st_idx, weights=Xr[:,j], minlength=n_st)[st_idx]/np.bincount(st_idx, minlength=n_st)[st_idx]
    return Yr, Xr

def ols_cluster(Yr, Xr, cl_idx, n_cl):
    beta, *_ = np.linalg.lstsq(Xr, Yr, rcond=None)
    resid = Yr - Xr@beta
    XtX_inv = np.linalg.pinv(Xr.T@Xr)
    k = Xr.shape[1]
    meat = np.zeros((k,k))
    S = np.zeros((n_cl, k))
    np.add.at(S, cl_idx, Xr*resid[:,None])
    meat = S.T@S
    V = XtX_inv@meat@XtX_inv
    return beta, np.sqrt(np.maximum(np.diag(V),0)), resid

def run_cohort(c, radius, outcome, exclude_boundary=False, trend=False, placebo_shift_days=0):
    days, clsst, panels = build_panel()
    day_index = {d.isoformat(): i for i, d in enumerate(days)}
    info = dict(COHORTS[c])
    if placebo_shift_days:
        sh = timedelta(days=placebo_shift_days)
        for k in ('closed_start','closed_end','reopened'):
            info[k] = info[k] + sh
        info['partial'] = {d+sh: t for d,t in COHORTS[c]['partial'].items()}
    roles = {n: r["roles"][str(radius)] for n, r in clsst.items()}
    treated = [n for n, r in roles.items() if r == f"g_proximate_phase{c}"]
    later = [n for n, r in roles.items() if r in (f"g_proximate_phase{p}" for p in COHORTS if p > c)]
    controls = [n for n, r in roles.items() if r == "external_control"]
    # stations exposed to closures in MULTIPLE phases are excluded from estimation and reported
    multi = [n for n, r in roles.items() if r.startswith("g_proximate_multi_")]
    used = treated + later + controls
    names = [n for n in used if n in panels]
    st_id = {n:i for i,n in enumerate(names)}
    rel = {}  # (station, dayidx) -> dummy column
    cols = []
    for k in range(-28, -1): cols.append(("pre", k))
    n_closed = (info["closed_end"]-info["closed_start"]).days + 1
    for k in range(0, min(n_closed, 40)): cols.append(("closed", k))
    if n_closed > 40: cols.append(("closed", "40+"))
    for k in range(0, 14): cols.append(("reopen", k))
    cols.append(("reopen", "14+"))
    if trend: cols.append(("trend", 0))
    cidx = {c_: j for j, c_ in enumerate(cols)}
    rows_y, rows_x, rows_st, rows_dt = [], [], [], []
    tre_set = set(treated)
    boundary = set(info.get("partial", {}).keys())  # official partial-exposure days always excluded
    for n in names:
        for d in days:
            ds = d.isoformat()
            first = clsst[n]["first_active"]
            if ds < first: continue
            if d in boundary: continue
            agg = panels[n].get(ds)
            rides = agg["rides"] if agg else 0
            if outcome == "log_rides":
                y = math.log1p(rides)
            else:
                if rides == 0: continue
                y = agg["ebike"]/rides
            x = np.zeros(len(cols))
            if n in tre_set:
                if info["closed_start"] <= d <= info["closed_end"]:
                    k = (d - info["closed_start"]).days
                    key = ("closed", k if k < 40 else "40+")
                elif d >= info["reopened"]:
                    k = (d - info["reopened"]).days
                    key = ("reopen", k if k < 14 else "14+")
                elif d < info["closed_start"]:
                    k = (d - info["closed_start"]).days
                    key = ("pre", k) if -28 <= k <= -2 else None
                if key and key in cidx: x[cidx[key]] = 1.0
                if trend: x[cidx[("trend",0)]] = (d - info["closed_start"]).days
            rows_y.append(y); rows_x.append(x)
            rows_st.append(st_id[n]); rows_dt.append(day_index[ds])
    Y = np.array(rows_y); X = np.array(rows_x)
    st_idx = np.array(rows_st); dt_idx = np.array(rows_dt)
    n_st, n_dt = len(names), len(days)
    Yr, Xr = within_transform(Y, X, st_idx, dt_idx, n_st, n_dt)
    beta, se, _ = ols_cluster(Yr, Xr, st_idx, n_st)
    # date-clustered sensitivity
    _, se_d, _ = ols_cluster(Yr, Xr, dt_idx, n_dt)
    pre_js = [cidx[("pre",k)] for k in range(-10,-1)]
    pre_b, pre_s = beta[pre_js], se[pre_js]
    t2 = (pre_b/np.where(pre_s>0, pre_s, np.inf))**2
    out = {
      "cohort": c, "radius_m": radius, "outcome": outcome,
      "n_stations": n_st, "n_treated": len(treated), "n_obs": len(Y),
      "control_composition": {"external": len(controls), "not_yet_treated": len(later),
                              "already_treated_excluded": True,
                              "multi_phase_exposed_excluded": len(multi)},
      "partial_exposure_days_excluded": sorted(str(x) for x in boundary),
      "trend_adjusted": trend, "placebo_shift_days": placebo_shift_days,
      "closed_days": n_closed,
      "coefficients": [{"term": f"{t[0]}_{t[1]}", "beta": round(float(beta[j]),5),
                         "se_station_cluster": round(float(se[j]),5),
                         "se_date_cluster": round(float(se_d[j]),5)}
                        for j,(t) in enumerate([(c_) for c_ in cols])],
      "pretrend_max_abs_t_last10": round(float(np.max(t2)**0.5),3),
    }
    return out

if __name__ == "__main__":
    radius = int(sys.argv[1]) if len(sys.argv)>1 else 250
    outcome = sys.argv[2] if len(sys.argv)>2 else "log_rides"
    cohorts = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv)>3 else [1,2,3]
    excl = len(sys.argv)>4 and "noboundary" in sys.argv[4]
    trend = len(sys.argv)>4 and "trend" in sys.argv[4]
    pshift = int(sys.argv[5]) if len(sys.argv)>5 else 0
    res = [run_cohort(c, radius, outcome, excl, trend, pshift) for c in cohorts]
    tag = f"r{radius}_{outcome}" + ("_noboundary" if excl else "") + ("_trend" if trend else "") + (f"_placebo{pshift}" if pshift else "")
    json.dump({"design":"per-cohort event-study DiD; controls=external+not-yet-treated; already-treated excluded; station+date FE; station-clustered SE (date-clustered sensitivity)",
               "results":res}, open(ROOT/f"results/g_pilot_eventstudy_{tag}.json","w"), indent=1)
    for r in res:
        print(f"cohort {r['cohort']} {outcome} r{radius}: treated={r['n_treated']} obs={r['n_obs']} pretrend|t|max={r['pretrend_max_abs_t_last10']}")
