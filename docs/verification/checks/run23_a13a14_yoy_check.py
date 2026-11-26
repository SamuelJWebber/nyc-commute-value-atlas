"""Verification run 23 (ledger: docs/verification/README.md).

Re-derives the A13/A14 member_ebike_share raw changes, year-ago reference
changes, and diffs-vs-treated-baseline from the saved panel
results/price_usage_v1.json and asserts they match the committed
results/price_diffstudy_v1.json. Independently written check code;
descriptive computation integrity only. Recovered verbatim from the
2026-11-25 verification session. Run from the repo root:

    python3 docs/verification/checks/run23_a13a14_yoy_check.py
"""
import json

d = json.load(open("results/price_usage_v1.json"))
m = d["months"]
share = lambda mm: m[mm]["member_ebike_share"]


def mean(ms):
    return sum(share(x) for x in ms) / len(ms)


o = json.load(open("results/price_diffstudy_v1.json"))
for rid, pre, post, ypre, ypost in [
    ("A13", ["2023-12"], ["2024-02", "2024-03", "2024-04"], ["2022-12"], ["2023-02", "2023-03", "2023-04"]),
    ("A14", ["2024-05", "2024-06"], ["2024-08", "2024-09"], ["2023-05", "2023-06"], ["2023-08", "2023-09"]),
]:
    a = [e for e in o["events"] if e["registry_id"] == rid][0]["contrasts"]["member_ebike_share"]
    raw = mean(post) - mean(pre)
    yoy = mean(ypost) - mean(ypre)
    assert round(raw, 6) == a["raw_change"] and round(yoy, 6) == a["yoy_reference_change"] and round(raw - yoy, 6) == a["diff_vs_treated_baseline"], (rid, raw, yoy, a)
    print(rid, "PASS raw=%.6f yoy=%.6f diff=%.6f" % (raw, yoy, raw - yoy))
