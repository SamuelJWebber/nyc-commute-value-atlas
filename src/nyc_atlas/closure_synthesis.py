"""Cross-event synthesis of the G-weekend closure DiD runs (handoff N3).

OFFLINE: reads only saved results/g_weekend_*_did.json artifacts. Never
rebuilds panels and never reruns the 18 weekend studies (deterministic
from saved panels; rerunning adds nothing).

What this does:
  1. Classifies the 19 result files into primary events (17), the
     julaug2025 duplicate file, and the 2 snsens sensitivity variants.
  2. Assigns each primary event to a comparability tier BEFORE pooling:
     geography segment (north / south / clintonhill) and treatment
     intensity (full-segment closure vs partial). Pooling only happens
     inside a tier; a tier whose heterogeneity rejects a common effect
     is reported as non-poolable, not forced into one number.
  3. Per pool: fixed-effect inverse-variance estimate, Cochran's Q +
     I^2 heterogeneity, DerSimonian-Laird random-effects estimate with
     a prediction interval, and a robustness pool on a maximal
     calendar-non-overlapping subset (cross-event dependence caveat:
     per-run SEs are station-clustered but runs with overlapping
     windows share station effects; no cross-run covariance is saved,
     so the primary pool assumes cross-event independence and the
     non-overlapping subset is the check).
  4. Ordinary-weekend baseline check (key joint_placebo_fixed_effect):
     the same pooling machinery applied to b_other_weekend, each run's
     ordinary-weekend coefficient. This is a baseline adjustment
     diagnostic, NOT a pretrend or parallel-trends test (no leads or
     pre-period test exists in these runs).
  5. Multiplicity: Holm-adjusted p-values across the full family of
     17 primary contrasts (valid under arbitrary cross-event
     dependence), plus an exact two-sided sign test per pool.

Stdlib only (repo tests run offline, no scipy): chi-square and normal
tail probabilities are computed from series/continued-fraction
incomplete-gamma and erfc.
"""

import glob
import hashlib
import json
import math
import os

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "results")
OUT_PATH = os.path.join(RESULTS_DIR, "closure_synthesis_2026-11-26.json")

DUPLICATE_OF = {"g_weekend_2025_north_did.json": "north_julaug2025"}


# --- distribution tails (stdlib) -------------------------------------------

def _gammq(a, x):
    """Regularized upper incomplete gamma Q(a, x), Numerical Recipes."""
    if x < 0 or a <= 0:
        raise ValueError("bad args")
    if x < a + 1.0:
        # series for P, return 1 - P
        ap, s, delta = a, 1.0 / a, 1.0 / a
        for _ in range(1000):
            ap += 1.0
            delta *= x / ap
            s += delta
            if abs(delta) < abs(s) * 1e-14:
                break
        return 1.0 - s * math.exp(-x + a * math.log(x) - math.lgamma(a))
    # continued fraction for Q
    tiny = 1e-300
    b, c, d = x + 1.0 - a, 1.0 / tiny, 1.0 / (x + 1.0 - a)
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h * math.exp(-x + a * math.log(x) - math.lgamma(a))


def chi2_sf(x, df):
    if x <= 0:
        return 1.0
    return _gammq(df / 2.0, x / 2.0)


def normal_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def z_to_p_two_sided(z):
    return min(1.0, 2.0 * normal_sf(abs(z)))


# --- pooling ----------------------------------------------------------------

def fe_pool(estimates, ses):
    w = [1.0 / s ** 2 for s in ses]
    sw = sum(w)
    pooled = sum(wi * e for wi, e in zip(w, estimates)) / sw
    se = 1.0 / math.sqrt(sw)
    k = len(estimates)
    q = sum(wi * (e - pooled) ** 2 for wi, e in zip(w, estimates))
    df = k - 1
    q_p = chi2_sf(q, df) if df > 0 else None
    i2 = max(0.0, (q - df) / q) if q > 0 and df > 0 else 0.0
    return {
        "k": k,
        "pooled": pooled,
        "se": se,
        "ci95": [pooled - 1.96 * se, pooled + 1.96 * se],
        "approx_pct": (math.exp(pooled) - 1.0) * 100.0,
        "z": pooled / se,
        "p_two_sided": z_to_p_two_sided(pooled / se),
        "cochran_q": q,
        "q_df": df,
        "q_p": q_p,
        "i_squared": i2,
        "weights": [wi / sw for wi in w],
    }


def re_pool_dl(estimates, ses):
    """DerSimonian-Laird random effects + 95% prediction interval."""
    fe = fe_pool(estimates, ses)
    k = len(estimates)
    if k < 3:
        return {"k": k, "note": "random-effects not identified for k<3"}
    w = [1.0 / s ** 2 for s in ses]
    sw = sum(w)
    c = sw - sum(wi ** 2 for wi in w) / sw
    tau2 = max(0.0, (fe["cochran_q"] - (k - 1)) / c)
    wr = [1.0 / (s ** 2 + tau2) for s in ses]
    swr = sum(wr)
    pooled = sum(wi * e for wi, e in zip(wr, estimates)) / swr
    se = 1.0 / math.sqrt(swr)
    # prediction interval for a NEW event's effect (needs tau2 > 0 to differ)
    pi_se = math.sqrt(tau2 + se ** 2)
    return {
        "k": k,
        "pooled": pooled,
        "se": se,
        "ci95": [pooled - 1.96 * se, pooled + 1.96 * se],
        "approx_pct": (math.exp(pooled) - 1.0) * 100.0,
        "z": pooled / se,
        "p_two_sided": z_to_p_two_sided(pooled / se),
        "tau2_dl": tau2,
        "prediction_interval_95": [pooled - 1.96 * pi_se, pooled + 1.96 * pi_se],
    }


def holm_adjust(pvals):
    """Holm step-down adjusted p-values; valid under arbitrary dependence."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = (m - rank) * pvals[i]
        running = max(running, val)
        adj[i] = min(1.0, running)
    return adj


def sign_test_two_sided(k_pos, n):
    """Exact two-sided binomial sign test under p=0.5."""
    if n == 0:
        return None
    tail = sum(math.comb(n, i) for i in range(k_pos, n + 1)) / 2.0 ** n
    return min(1.0, 2.0 * tail) if 2 * k_pos >= n else min(
        1.0, 2.0 * sum(math.comb(n, i) for i in range(0, k_pos + 1)) / 2.0 ** n)


# --- classification -----------------------------------------------------------

def classify(fname, d):
    base = os.path.basename(fname)
    if base in DUPLICATE_OF:
        return "duplicate"
    if d.get("cohort", "").endswith("_snsens"):
        return "sensitivity"
    return "primary"


def segment_of(cohort):
    if cohort.startswith("north_"):
        return "north"
    if cohort.startswith("south_"):
        return "south"
    if cohort.startswith("clintonhill_"):
        return "clintonhill"
    raise ValueError("unknown segment for " + cohort)


def intensity_of(cohort):
    return "partial" if "partial" in cohort else "full"


def windows_overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def non_overlapping_subset(events):
    """Maximal-weight greedy subset with pairwise non-overlapping windows.

    Cross-event dependence caveat: runs whose calendar windows overlap
    share station-level effects, and no cross-run covariance is saved.
    This subset is the dependence robustness check; selection is by
    descending precision weight (deterministic, chosen before looking
    at the pooled result).
    """
    order = sorted(events, key=lambda e: -(1.0 / e["contrast_se"] ** 2))
    kept = []
    for e in order:
        if all(not windows_overlap(e["window"], k["window"]) for k in kept):
            kept.append(e)
    return sorted(kept, key=lambda e: e["cohort"])


# --- main --------------------------------------------------------------------

def load_events(results_dir=RESULTS_DIR):
    files = sorted(glob.glob(os.path.join(results_dir, "g_weekend_*_did.json")))
    events, duplicates, sensitivity = [], [], []
    for f in files:
        with open(f) as fh:
            raw = fh.read()
        d = json.loads(raw)
        sha = hashlib.sha256(raw.encode()).hexdigest()
        kind = classify(f, d)
        if kind == "duplicate":
            duplicates.append({
                "source_file": os.path.basename(f),
                "source_sha256": sha,
                "cohort": d.get("cohort"),
                "duplicate_of": DUPLICATE_OF[os.path.basename(f)],
            })
            continue
        rec = {
            "source_file": os.path.basename(f),
            "source_sha256": sha,
            "cohort": d.get("cohort"),
            "window": d["window"],
            "n_closure_days": len(d["closure_days"]),
            "closure_days": d["closure_days"],
            "n_treated": d["n_treated"],
            "n_controls": d["n_controls"],
            "contrast": d["contrast_closure_vs_ordinary_weekend_design_corrected"],
            "contrast_se": d["contrast_se"],
            "contrast_ci95": d["contrast_ci95"],
            "placebo_other_weekend": d["other_weekend_vs_weekday_coef_placebo"],
            "placebo_se": d["other_weekend_se"],
            "placebo_ci95": d["other_weekend_ci95"],
        }
        if kind == "sensitivity":
            sensitivity.append(rec)
        else:
            rec["segment"] = segment_of(d["cohort"])
            rec["intensity"] = intensity_of(d["cohort"])
            events.append(rec)
    return events, duplicates, sensitivity


def check_design_text(results_dir=RESULTS_DIR):
    """Flag result files whose prose `design` block describes a different
    cohort than the numeric fields (stale copy-paste from the julaug2025
    run). Numeric fields are per-file correct; the prose is not. Reported,
    not silently fixed: result artifacts are frozen."""
    notes = []
    for f in sorted(glob.glob(os.path.join(results_dir, "g_weekend_*_did.json"))):
        with open(f) as fh:
            d = json.load(fh)
        des = d.get("design", "")
        win_year = d["window"][0][:4]
        import re
        m = re.search(r"Cohort: ([^\n]+)", des)
        if m and win_year not in m.group(1):
            notes.append({
                "source_file": os.path.basename(f),
                "issue": "design prose describes a different cohort "
                         "(stale copy from the julaug2025 run); numeric "
                         "fields (window, closure_days, estimates) are "
                         "per-file correct",
                "design_cohort_line": m.group(1).strip()[:120],
                "actual_window": d["window"],
            })
    return notes


def pool_report(name, events):
    est = [e["contrast"] for e in events]
    ses = [e["contrast_se"] for e in events]
    fe = fe_pool(est, ses)
    re_ = re_pool_dl(est, ses)
    pl = fe_pool([e["placebo_other_weekend"] for e in events],
                 [e["placebo_se"] for e in events])
    n_pos = sum(1 for e in est if e > 0)
    subset = non_overlapping_subset(events)
    fe_sub = fe_pool([e["contrast"] for e in subset],
                     [e["contrast_se"] for e in subset]) if len(subset) >= 2 else None
    het_not_rejected = fe["q_p"] is not None and fe["q_p"] >= 0.05
    out = {
        "events": [e["cohort"] for e in events],
        "k": len(events),
        "fixed_effect": fe,
        "random_effects_dl": re_,
        "joint_placebo_fixed_effect": pl,
        "placebo_ci_excludes_zero": [
            e["cohort"] for e in events
            if e["placebo_ci95"][0] > 0 or e["placebo_ci95"][1] < 0],
        "sign_consistency": {
            "n_positive": n_pos, "n": len(est),
            "exact_two_sided_p": sign_test_two_sided(n_pos, len(est)),
        },
        "non_overlapping_subset": {
            "events": [e["cohort"] for e in subset],
            "fixed_effect": fe_sub,
        },
        "heterogeneity_not_rejected_05": het_not_rejected,
        "interpretation": (
            "Cochran's Q does not reject homogeneity at 0.05; that is NOT "
            "proof of a common causal effect or of comparability. The "
            "fixed-effect pool below is a precision-weighted average of "
            "per-event design-corrected ASSOCIATIONS under the cross-event "
            "independence assumption stated in dependence_caveat."
            if het_not_rejected else
            "Cochran's Q rejects a common effect: these events are NOT "
            "comparable as one number. Report the random-effects mean and "
            "prediction interval (between-event spread), the "
            "non-overlapping subset pool, and the sign distribution; do "
            "not quote the fixed-effect pool as 'the' effect."),
    }
    return out


def main():
    events, duplicates, sensitivity = load_events()
    artifact_notes = check_design_text()

    # Multiplicity family = all 17 primary contrasts (all segments).
    z = [e["contrast"] / e["contrast_se"] for e in events]
    raw_p = [z_to_p_two_sided(v) for v in z]
    holm = holm_adjust(raw_p)
    family = []
    for e, zp, hp in zip(events, raw_p, holm):
        family.append({
            "cohort": e["cohort"],
            "segment": e["segment"],
            "intensity": e["intensity"],
            "contrast": e["contrast"],
            "contrast_se": e["contrast_se"],
            "ci95": e["contrast_ci95"],
            "approx_pct": (math.exp(e["contrast"]) - 1.0) * 100.0,
            "p_raw": zp,
            "p_holm": hp,
            "holm_significant_05": hp < 0.05,
        })

    pools = {}
    tiers = {}
    for e in events:
        key = (e["segment"], e["intensity"])
        tiers.setdefault(key, []).append(e)
    for (seg, inten), evs in sorted(tiers.items()):
        name = seg if inten == "full" and seg in ("north", "south") else \
            "%s_%s" % (seg, inten)
        if len(evs) >= 2:
            pools[name] = pool_report(name, sorted(evs, key=lambda e: e["cohort"]))
        else:
            e = evs[0]
            pools[name] = {
                "events": [e["cohort"]], "k": 1,
                "single_event": {
                    "contrast": e["contrast"], "se": e["contrast_se"],
                    "ci95": e["contrast_ci95"],
                    "approx_pct": (math.exp(e["contrast"]) - 1.0) * 100.0},
                "interpretation": "Single event in this comparability "
                                  "tier; no pooling possible.",
            }

    out = {
        "title": "Cross-event synthesis: G weekend closure DiD runs (N3)",
        "date": "2026-11-26",
        "labels": ["proxy-treatment", "exploratory", "synthesis"],
        "estimand": "Per-event design-corrected ASSOCIATION contrast: "
                    "closure-day difference in log1p(rides) at treated "
                    "stations relative to ordinary weekends at the same "
                    "stations (b_closure - b_other_weekend), SE from each "
                    "run's joint within-run station-clustered covariance. "
                    "Contrast choice was made after initial model review "
                    "and is NOT pre-declared (disclosed in each run's "
                    "design block). With proxy exposures and a post-hoc "
                    "contrast, these are associations, not established "
                    "closure causal effects.",
        "inputs": {
            "primary_events": len(events),
            "duplicates_excluded": [
                {"file": d["source_file"], "duplicate_of": d["duplicate_of"]}
                for d in duplicates],
            "sensitivity_variants_excluded": [s["cohort"] for s in sensitivity],
        },
        "event_table": family,
        "multiplicity": {
            "family_size": len(events),
            "method": "Holm step-down across all primary contrasts; valid "
                      "under arbitrary cross-event dependence.",
            "holm_significant_05": [f["cohort"] for f in family
                                    if f["holm_significant_05"]],
            "prior_warning": "docs/causal-event-registry.md model-run "
                             "accounting already carries the multiplicity "
                             "warning for these runs.",
        },
        "comparability_tiers": {
            "rule": "Pool only within (geography segment, treatment "
                    "intensity). Partial closures and single-event "
                    "geographies are reported standalone. The julaug2025 "
                    "duplicate file and snsens variants never enter pools.",
            "tiers": {("%s/%s" % k): [e["cohort"] for e in v]
                      for k, v in sorted(tiers.items())},
        },
        "pools": pools,
        "artifact_notes": artifact_notes,
        "dependence_caveat": "SE unit: each per-run SE is clustered by "
                             "station WITHIN that run (computed in the run). "
                             "Pooled SEs are inverse-variance combinations "
                             "of those per-run SEs under a cross-event "
                             "INDEPENDENCE assumption - no cross-run "
                             "covariance is saved, so pooled SEs are NOT "
                             "cluster-robust across events and are not "
                             "labeled as such. The non-overlapping-window "
                             "subset removes calendar-window overlap only; "
                             "it does not by itself cluster station-level "
                             "or serial dependence. The sign test and Holm "
                             "adjustment are valid under arbitrary "
                             "dependence.",
        "input_hashes": {e["cohort"]: e["source_sha256"] for e in events},
    }
    with open(OUT_PATH, "w") as fh:
        json.dump(out, fh, indent=2)
    print("wrote", OUT_PATH)
    print("primary events:", len(events))
    for name, p in sorted(pools.items()):
        if "fixed_effect" in p:
            fe = p["fixed_effect"]
            print("%s: k=%d FE=%+.4f (se %.4f) Q p=%.4g I2=%.2f "
                  "common_effect=%s sign %d/%d p=%.4g" % (
                      name, p["k"], fe["pooled"], fe["se"],
                      fe["q_p"], fe["i_squared"],
                      p["heterogeneity_not_rejected_05"],
                      p["sign_consistency"]["n_positive"],
                      p["sign_consistency"]["n"],
                      p["sign_consistency"]["exact_two_sided_p"]))
        else:
            print("%s: single event %s %+.4f" % (
                name, p["events"][0], p["single_event"]["contrast"]))
    print("Holm-significant (0.05):",
          out["multiplicity"]["holm_significant_05"])
    print("artifact notes:", len(artifact_notes))
    return out


if __name__ == "__main__":
    main()
