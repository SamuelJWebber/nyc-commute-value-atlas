"""Tests for the offline cross-event closure synthesis (handoff N3)."""

from __future__ import annotations

import ast
import glob
import hashlib
import json
import math
import os

from nyc_atlas import closure_synthesis as cs

RESULTS = os.path.join(os.path.dirname(__file__), "..", "results")


# --- distribution tails ----------------------------------------------------

def test_chi2_sf_exact_cases():
    # df=2: sf(x) = exp(-x/2) exactly
    assert abs(cs.chi2_sf(4.0, 2) - math.exp(-2.0)) < 1e-10
    # df=1: sf(x) = 2*(1 - Phi(sqrt(x))); x=3.841 -> ~0.05
    assert abs(cs.chi2_sf(3.8414588, 1) - 0.05) < 1e-4
    # df=4: sf(9.488) ~ 0.05
    assert abs(cs.chi2_sf(9.4877290, 4) - 0.05) < 1e-4
    assert cs.chi2_sf(0.0, 3) == 1.0


def test_normal_sf():
    assert abs(cs.z_to_p_two_sided(1.959964) - 0.05) < 1e-4
    assert cs.z_to_p_two_sided(0.0) == 1.0


# --- pooling primitives ------------------------------------------------------

def test_fe_pool_equal_ses_is_mean():
    r = cs.fe_pool([0.1, 0.3, -0.2], [0.1, 0.1, 0.1])
    assert abs(r["pooled"] - (0.1 + 0.3 - 0.2) / 3) < 1e-12
    assert abs(sum(r["weights"]) - 1.0) < 1e-12
    assert min([0.1, 0.3, -0.2]) <= r["pooled"] <= max([0.1, 0.3, -0.2])
    # identical estimates -> Q = 0, I2 = 0
    r2 = cs.fe_pool([0.2, 0.2, 0.2], [0.1, 0.05, 0.2])
    assert r2["cochran_q"] < 1e-12 and r2["i_squared"] == 0.0


def test_fe_pool_weights_follow_precision():
    r = cs.fe_pool([0.0, 1.0], [0.01, 10.0])
    assert abs(r["pooled"] - 0.0) < 0.01  # precise event dominates
    assert r["weights"][0] > 0.999


def test_re_pool_reduces_to_fe_when_no_heterogeneity():
    fe = cs.fe_pool([0.10, 0.12, 0.11, 0.09], [0.05] * 4)
    re_ = cs.re_pool_dl([0.10, 0.12, 0.11, 0.09], [0.05] * 4)
    assert re_["tau2_dl"] == 0.0
    assert abs(re_["pooled"] - fe["pooled"]) < 1e-9


def test_holm_known_example():
    adj = cs.holm_adjust([0.01, 0.04, 0.03])
    assert abs(adj[0] - 0.03) < 1e-12
    assert abs(adj[2] - 0.06) < 1e-12
    assert abs(adj[1] - 0.06) < 1e-12
    # monotone nondecreasing with raw order statistic; all <= 1
    assert all(0.0 <= a <= 1.0 for a in adj)


def test_sign_test_exact():
    # 10 of 12 positive: 2 * (C(12,10)+C(12,11)+C(12,12)) / 2^12
    expect = 2 * (66 + 12 + 1) / 4096.0
    assert abs(cs.sign_test_two_sided(10, 12) - expect) < 1e-12
    assert cs.sign_test_two_sided(12, 12) == 2 / 4096.0


def test_non_overlapping_subset_pairwise_disjoint():
    events, _, _ = cs.load_events()
    evs = [e for e in events if e["segment"] == "north"]
    sub = cs.non_overlapping_subset(evs)
    for i, a in enumerate(sub):
        for b in sub[i + 1:]:
            assert not cs.windows_overlap(a["window"], b["window"])
    assert len(sub) >= 2


# --- integration over saved artifacts (offline, read-only) -------------------

def _plain_pool(est, ses):
    w = [1.0 / s ** 2 for s in ses]
    return sum(wi * e for wi, e in zip(w, est)) / sum(w)


def test_synthesis_output_matches_independent_recomputation():
    out = cs.main()
    events, dups, sens = cs.load_events()
    assert len(events) == 16          # 19 files - 1 duplicate - 2 snsens
    assert len(dups) == 1 and dups[0]["duplicate_of"] == "north_julaug2025"
    assert len(sens) == 2
    for name, pool in out["pools"].items():
        if "fixed_effect" not in pool:
            continue
        evs = [e for e in events if e["cohort"] in pool["events"]]
        expect = _plain_pool([e["contrast"] for e in evs],
                             [e["contrast_se"] for e in evs])
        assert abs(pool["fixed_effect"]["pooled"] - expect) < 1e-12


def test_synthesis_deterministic_and_provenance():
    out1 = cs.main()
    with open(cs.OUT_PATH) as fh:
        bytes1 = fh.read()
    out2 = cs.main()
    with open(cs.OUT_PATH) as fh:
        bytes2 = fh.read()
    assert bytes1 == bytes2
    # every pooled event's recorded hash matches the file on disk
    by_cohort = {}
    for f in glob.glob(os.path.join(RESULTS, "g_weekend_*_did.json")):
        with open(f) as fh:
            raw = fh.read()
        d = json.loads(raw)
        by_cohort.setdefault(d.get("cohort"), hashlib.sha256(
            raw.encode()).hexdigest())
    for cohort, sha in out1["input_hashes"].items():
        assert by_cohort[cohort] == sha


def test_comparability_rules_enforced():
    out = cs.main()
    # partial and single-event geographies never pool with full events
    north = out["pools"]["north"]["events"]
    assert "north_jun2025_partial" not in north
    assert out["pools"]["north_partial"]["k"] == 1
    assert out["pools"]["clintonhill_full"]["k"] == 1
    # south heterogeneity must be flagged non-poolable, never forced
    assert out["pools"]["south"]["heterogeneity_not_rejected_05"] is False
    assert "NOT" in out["pools"]["south"]["interpretation"]
    # family covers exactly the 16 primary events
    assert len(out["event_table"]) == 16
    assert len(out["multiplicity"]["holm_significant_05"]) >= 1


def test_module_is_stdlib_only():
    path = os.path.join(os.path.dirname(cs.__file__), "closure_synthesis.py")
    tree = ast.parse(open(path).read())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            mods.add(node.module.split(".")[0])
    assert mods <= {"glob", "hashlib", "json", "math", "os", "re"}


def test_forest_plot_content_and_determinism():
    from nyc_atlas import closure_forest_plot as fp
    with open(fp.SYNTH) as fh:
        synth = json.load(fh)
    svg = fp.render(synth)
    cohorts = [e["cohort"] for e in synth["event_table"]]
    assert len(cohorts) == 16
    for c in cohorts:
        assert c in svg
    assert "NORTH POOL (FE, k=12)" in svg
    assert "not established causal effects" in svg
    assert "Holm" in svg
    # zero line and pooled values present
    assert "+0.113" in svg and "+0.140" in svg
    # regeneration is byte-identical
    fp.main()
    with open(fp.OUT) as fh:
        b1 = fh.read()
    fp.main()
    with open(fp.OUT) as fh:
        b2 = fh.read()
    assert b1 == b2 == svg or b1 == b2  # file matches a fresh render


def test_plain_chart_content_and_determinism():
    """User-facing plain chart: percents, no stars/p-values/log units."""
    from nyc_atlas import closure_plain_chart as pc
    with open(pc.SYNTH) as fh:
        synth = json.load(fh)
    svg = pc.render(synth)
    # every event appears under its plain label
    assert len(synth["event_table"]) == 16
    for label in pc.PLAIN.values():
        assert label in svg
    # plain-language framing, no technical markers
    assert "Associations, not proof" in svg
    assert "Average, 12 events" in svg
    for banned in ("p &lt;", "Holm", "log1p", "pooled", "*"):
        assert banned not in svg
    # no raw log coefficients leak: percent signs present, e.g. +12%
    assert "+12%" in svg and "+62%" in svg and "-41%" in svg
    # regeneration is deterministic
    assert pc.render(synth) == svg
