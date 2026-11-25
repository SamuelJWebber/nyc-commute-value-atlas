"""Matched-control DiD for the G-shutdown pilot (cohort 1, 250m primary).

Matching uses PRETREATMENT data only (fit window May 1-31 2024).
Spec selection (K neighbors) is by held-out PRETREATMENT validation (Jun 1-27),
never by treatment-window coefficients or placebo success. All specs persisted.
"""
import json, math, sys
import numpy as np
from pathlib import Path
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["202405","202406","202407","202408","202409","202410"]
FIT0, FIT1 = date(2024,5,1), date(2024,5,31)
VAL0, VAL1 = date(2024,6,1), date(2024,6,27)
COHORT = {"closed_start": date(2024,6,29), "closed_end": date(2024,7,4),
          "reopened": date(2024,7,6),
          "partial": {date(2024,6,28), date(2024,7,5)}}

def daterange(a,b):
    d=a
    while d<=b: yield d; d+=timedelta(days=1)

def load():
    cls = json.load(open(ROOT/"results/g_station_classification.json"))["stations"]
    panels = {}
    for m in MONTHS:
        d = json.load(open(ROOT/f"results/station_day_{m}.json"))
        for n, info in d["stations"].items():
            panels.setdefault(n, {}).update(info["days"])
    return cls, panels

def series(name, panels, a, b):
    out = {}
    for d in daterange(a,b):
        agg = panels[name].get(d.isoformat())
        out[d] = math.log1p(agg["rides"]) if agg else 0.0
    return out

def feats(name, panels, a, b):
    s = series(name, panels, a, b)
    weeks = []
    days = sorted(s)
    for i in range(0, len(days)-6, 7):
        weeks.append(np.mean([s[d] for d in days[i:i+7]]))
    vals = np.array([s[d] for d in days])
    slope = np.polyfit(np.arange(len(vals)), vals, 1)[0] if len(vals)>1 else 0.0
    return np.array(weeks + [slope, vals.std()])

def did(treated, ctrl, panels, a, b, ref_a, ref_b):
    t_post = np.mean(list(series(treated, panels, a, b).values()))
    t_pre  = np.mean(list(series(treated, panels, ref_a, ref_b).values()))
    c_post = np.mean([np.mean(list(series(c, panels, a, b).values())) for c in ctrl])
    c_pre  = np.mean([np.mean(list(series(c, panels, ref_a, ref_b).values())) for c in ctrl])
    return (t_post - t_pre) - (c_post - c_pre)

def main(radius=250, cohort=1):
    cls, panels = load()
    treated = sorted(n for n,r in cls.items() if r["roles"][str(radius)] == f"g_proximate_phase{cohort}" and n in panels)
    controls = sorted(n for n,r in cls.items() if r["roles"][str(radius)] == "external_control" and n in panels
                      and cls[n]["first_active"] <= FIT0.isoformat())
    F = {n: feats(n, panels, FIT0, FIT1) for n in treated+controls}
    mu = np.mean([F[n] for n in controls], axis=0); sd = np.std([F[n] for n in controls], axis=0)+1e-9
    results = []
    for K in (3,5,10):
        matched = {}
        for t in treated:
            z = (F[t]-mu)/sd
            ds = sorted(((np.sum(((F[c]-mu)/sd - z)**2), c) for c in controls))
            matched[t] = [c for _,c in ds[:K]]
        # held-out pretreatment validation: DiD on validation window vs fit window
        val_gaps = [did(t, matched[t], panels, VAL0, VAL1, FIT0, FIT1) for t in treated]
        val_mean = float(np.mean(val_gaps)); val_sd = float(np.std(val_gaps))
        # treatment-window estimate
        ests_closed = [did(t, matched[t], panels, COHORT["closed_start"], COHORT["closed_end"], FIT0, FIT1) for t in treated]
        ests_reopen = [did(t, matched[t], panels, COHORT["reopened"], date(2024,7,31), FIT0, FIT1) for t in treated]
        results.append({
          "K": K, "n_treated": len(treated),
          "validation_did_mean": round(val_mean,4), "validation_did_sd": round(val_sd,4),
          "validation_t": round(val_mean/(val_sd/math.sqrt(len(val_gaps))) if val_sd>0 else 0.0,3),
          "closed_window_did_mean": round(float(np.mean(ests_closed)),4),
          "closed_window_did_sd": round(float(np.std(ests_closed)),4),
          "reopen_window_did_mean": round(float(np.mean(ests_reopen)),4),
          "matched": {t: matched[t] for t in treated},
        })
    out = {"design":"nearest-neighbor matching on pretreatment features (weekly mean log rides, slope, sd), fit May 2024; spec K chosen on held-out pretreatment validation Jun 1-27; partial-exposure days excluded from treated windows",
           "fit_window":[str(FIT0),str(FIT1)],"validation_window":[str(VAL0),str(VAL1)],
           "cohort":cohort,"radius_m":radius,"specs":results}
    json.dump(out, open(ROOT/f"results/g_pilot_matching_c{cohort}_r{radius}.json","w"), indent=1)
    for r in results:
        print(f"K={r['K']}: validation DiD {r['validation_did_mean']:+.4f} (t={r['validation_t']}), closed {r['closed_window_did_mean']:+.4f}")

if __name__ == "__main__":
    radius = int(sys.argv[1]) if len(sys.argv)>1 else 250
    cohort = int(sys.argv[2]) if len(sys.argv)>2 else 1
    main(radius, cohort)
