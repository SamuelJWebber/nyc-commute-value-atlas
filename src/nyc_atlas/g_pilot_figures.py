"""Diagnostic and effect figures for the G-2024 pilot event study.

Every figure shows the checks behind the result, not just the effect:
pretrend coefficients, placebo-shifted specs, trend-adjusted specs, and
the matched-control validation that failed. Nothing here is a confirmed
causal estimate - the pretrends fail, so all during/post coefficients are
labeled associations.

Reads the persisted result JSONs (failed specs included) and writes PNGs
to results/figures/.
"""

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = os.path.join(os.path.dirname(__file__), "..", "..", "results")
FIGDIR = os.path.join(RESULTS, "figures")

FILES = {
    ("r250", "base"): "g_pilot_eventstudy_r250_log_rides.json",
    ("r250", "placebo-35"): "g_pilot_eventstudy_r250_log_rides_placebo-35.json",
    ("r250", "trend"): "g_pilot_eventstudy_r250_log_rides_trend.json",
    ("r500", "base"): "g_pilot_eventstudy_r500_log_rides.json",
    ("r500", "placebo-35"): "g_pilot_eventstudy_r500_log_rides_placebo-35.json",
    ("r500", "trend"): "g_pilot_eventstudy_r500_log_rides_trend.json",
}
MATCHING = "g_pilot_matching_c1_r250.json"


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return json.load(f)


def term_x(term):
    """Map a term name to its x position relative to closure start (day 0)."""
    if term.startswith("pre_"):
        return int(term.split("_")[1])  # already negative
    if term.startswith("closed_"):
        return int(term.split("_")[1].rstrip("+")) - 1  # closed_1 -> day 0
    if term.startswith("reopen_"):
        # reopen_1 is the first day after the closure window
        return int(term.split("_")[1].rstrip("+")) + 99  # patched by caller
    raise ValueError(term)


def series(block, closed_days):
    """Return xs, betas, ses for one cohort block, in day order."""
    xs, betas, ses = [], [], []
    for c in block["coefficients"]:
        t = c["term"]
        if t.startswith("pre_"):
            x = int(t.split("_")[1])
        elif t.startswith("closed_"):
            x = int(t.split("_")[1].rstrip("+")) - 1
        else:  # reopen_k -> day closed_days + k - 1
            x = closed_days + int(t.split("_")[1].rstrip("+")) - 1
        xs.append(x)
        betas.append(c["beta"])
        ses.append(c["se_station_cluster"])
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    return ([xs[i] for i in order], [betas[i] for i in order],
            [ses[i] for i in order])


def fig_eventstudy(cohort=1):
    """Coefficient paths for r250 base / placebo / trend, one cohort."""
    fig, ax = plt.subplots(figsize=(9, 5.2))
    specs = [(("r250", "base"), "estimated", "#1a1a1a", "o"),
             (("r250", "placebo-35"), "placebo (fake closure 35 days earlier)",
              "#b00020", "s"),
             (("r250", "trend"), "station-trend adjusted", "#1f6fb5", "^")]
    for key, label, color, marker in specs:
        d = load(FILES[key])
        blk = next(b for b in d["results"] if b["cohort"] == cohort)
        xs, betas, ses = series(blk, blk["closed_days"])
        lo = [b - 1.96 * s for b, s in zip(betas, ses)]
        hi = [b + 1.96 * s for b, s in zip(betas, ses)]
        ax.plot(xs, betas, marker=marker, ms=3, lw=1, color=color, label=label)
        ax.fill_between(xs, lo, hi, color=color, alpha=0.12)
    ax.axvline(-0.5, color="grey", lw=1, ls="--")
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("days relative to closure start (G train, cohort %d)" % cohort)
    ax.set_ylabel("coefficient on log daily station rides")
    ax.set_title("Event study with its own diagnostics - pretrends and placebo fail,\n"
                 "so during/post coefficients are associations, not causal effects")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    out = os.path.join(FIGDIR, "g_pilot_eventstudy_cohort%d.png" % cohort)
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def fig_radius_compare(cohort=1):
    """r250 vs r500 base specs: nothing survives the wider radius."""
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for key, label, color in [(("r250", "base"), "250 m treatment radius", "#1a1a1a"),
                              (("r500", "base"), "500 m treatment radius", "#1f6fb5")]:
        d = load(FILES[key])
        blk = next(b for b in d["results"] if b["cohort"] == cohort)
        xs, betas, ses = series(blk, blk["closed_days"])
        ax.plot(xs, betas, marker="o", ms=3, lw=1, color=color, label=label)
        ax.fill_between(xs, [b - 1.96 * s for b, s in zip(betas, ses)],
                        [b + 1.96 * s for b, s in zip(betas, ses)],
                        color=color, alpha=0.12)
    ax.axvline(-0.5, color="grey", lw=1, ls="--")
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("days relative to closure start (cohort %d)" % cohort)
    ax.set_ylabel("coefficient on log daily station rides")
    ax.set_title("Radius sensitivity - the 500 m spec dilutes the signal;\n"
                 "no specification survives all robustness checks")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    out = os.path.join(FIGDIR, "g_pilot_radius_compare_cohort%d.png" % cohort)
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def fig_matching_validation():
    """Matched-control specs: pretreatment validation DiD vs event windows.

    The validation bars are pretreatment - they should be near zero for a
    valid control group. They are not (+0.11 to +0.13 log points), which is
    why the matched design was rejected; the event-window bars sit on the
    same pretreatment bias and cannot be read as adjusted effects.
    Whiskers are 95% CIs of the mean: SE = sd/sqrt(n_treated), the same
    estimator behind validation_t in the result JSON (one-sample t over
    station-level DiD gaps, 11 df, iid-assumed, not cluster-robust; with
    only 12 treated stations the intervals are approximate).
    """
    d = load(MATCHING)
    fig, ax = plt.subplots(figsize=(9, 5.2))
    labels, vals, ses, colors = [], [], [], []
    for s in d["specs"]:
        labels.append("K=%d\nvalidation\n(pretreatment)" % s["K"])
        vals.append(s["validation_did_mean"])
        ses.append(s["validation_did_sd"] / (s["n_treated"] ** 0.5))
        colors.append("#b00020")
    for s in d["specs"][:1]:
        labels.append("K=%d\nclosed window" % s["K"])
        vals.append(s["closed_window_did_mean"])
        ses.append(s["closed_window_did_sd"] / (s["n_treated"] ** 0.5))
        colors.append("#1a1a1a")
        labels.append("K=%d\nreopen window" % s["K"])
        vals.append(s["reopen_window_did_mean"])
        ses.append(s["closed_window_did_sd"] / (s["n_treated"] ** 0.5))
        colors.append("#1a1a1a")
    xs = range(len(labels))
    # t critical for 95% with 11 df (n=12 treated stations), not the 1.96
    # normal value: the sample is small.
    tcrit_11 = 2.201
    ax.bar(xs, vals, yerr=[tcrit_11 * v for v in ses], color=colors, alpha=0.8,
           capsize=3, error_kw=dict(lw=1))
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("diff-in-diff of log daily rides (treated minus matched)")
    ax.set_title("Matched-control design failed validation - red bars are pretreatment gaps\n"
                 "(+0.11 to +0.13 log points, one-sample t=3.2-3.5 on 12 stations)\n"
                 "and should be zero; event-window bars face the same comparison problem (not effects)")
    ax.text(0.01, 0.97,
            "Intervals: 95% t CI of the mean, 11 df. Stations treated as independent;\n"
            "spatial correlation between nearby stations would widen them.",
            transform=ax.transAxes, fontsize=7.5, color="#555555", va="top")
    fig.tight_layout()
    out = os.path.join(FIGDIR, "g_pilot_matching_validation.png")
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out


def main():
    os.makedirs(FIGDIR, exist_ok=True)
    outs = []
    for cohort in (1, 2, 3):
        outs.append(fig_eventstudy(cohort))
    outs.append(fig_radius_compare(1))
    outs.append(fig_matching_validation())
    for o in outs:
        print(o, os.path.getsize(o), "bytes")


if __name__ == "__main__":
    main()
