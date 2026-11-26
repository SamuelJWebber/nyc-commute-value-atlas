"""Verification run 19 (ledger: docs/verification/README.md).

Re-derives A15/A16/A17 member_ebike_share pre/post window means from the
saved panel results/price_usage_v1.json and asserts they match the
committed results/price_diffstudy_v1.json. Independently written check
code (different loops, same inputs); says nothing about causal validity.
Recovered from the 2026-11-25 verification session (original covered A16;
extended to A15/A17 in the same form). Run from the repo root:

    python3 docs/verification/checks/run19_price_windows_check.py
"""
import json

d = json.load(open("results/price_usage_v1.json"))
m = d["months"]
share = lambda mm: m[mm]["member_ebike_share"]


def mean(ms):
    return sum(share(x) for x in ms) / len(ms)


o = json.load(open("results/price_diffstudy_v1.json"))
windows = {
    "A15": (["2024-11", "2024-12"], ["2025-02", "2025-03", "2025-04"]),
    "A16": (["2025-11", "2025-12"], ["2026-02", "2026-03", "2026-04"]),
    "A17": (["2025-11", "2025-12"], ["2026-02", "2026-03", "2026-04"]),
}
for rid, (pre_ms, post_ms) in windows.items():
    a = [e for e in o["events"] if e["registry_id"] == rid][0]["contrasts"]["member_ebike_share"]
    pre, post = round(mean(pre_ms), 6), round(mean(post_ms), 6)
    assert pre == a["pre"] and post == a["post"], (rid, pre, post, a)
    print(f"{rid} check PASS: pre={pre} post={post}")
