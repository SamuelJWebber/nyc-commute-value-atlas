"""A15-A17 price-event differential study (registry), v1.

Reads results/price_usage_v1.json (built by bike_price_usage.py from the
official monthly tripdata zips; per-month validation recorded there) and
computes DESCRIPTIVE differential contrasts around the verified member
e-bike per-minute price events. Follows docs/price-usage-design.md.

Hard limits (from the design doc, restated in the output):
- System-wide price changes: no untreated NYC control group. YoY baseline
  months carry their own price events (treated baselines, not controls).
- member_casual is ride-time status, not plan identity: the 2026-01-28
  annual-fee margin is NOT separately identifiable (A17 is reported as
  part of the combined Jan-2026 window with that qualification).
- Monthly resolution; fractional-treatment months excluded in the
  sensitivity cut. Supply grew over the window; levels are reported
  beside shares. No causal claims.

A13 pre window is a single month (2023-12; the 202311 panel is not built)
and includes the holiday season - extra noise, flagged in the output; its
YoY reference (2022-12 vs 2023-02..04) has the same single-December
structure, so both windows are noisy in the same direction. A14's YoY
reference (2023-05..06 vs 2023-08..09) is built from the annual 2023 zip.

Run: python src/nyc_atlas/price_diffstudy.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "results/price_usage_v1.json"
DEST = ROOT / "results/price_diffstudy_v1.json"

# (registry_id, event date, pre months, post months, fractional month, yoy pre, yoy post)
EVENTS = [
    ("A13", "2024-01-04", ["2023-12"], ["2024-02", "2024-03", "2024-04"], "2024-01", ["2022-12"], ["2023-02", "2023-03", "2023-04"]),
    ("A14", "2024-07-10", ["2024-05", "2024-06"], ["2024-08", "2024-09"], "2024-07", ["2023-05", "2023-06"], ["2023-08", "2023-09"]),
    ("A15", "2025-01-06", ["2024-11", "2024-12"], ["2025-02", "2025-03", "2025-04"], "2025-01", None, None),
    ("A16", "2026-01-05", ["2025-11", "2025-12"], ["2026-02", "2026-03", "2026-04"], "2026-01", ["2024-11", "2024-12"], ["2025-02", "2025-03", "2025-04"]),
    ("A17", "2026-01-28", ["2025-11", "2025-12"], ["2026-02", "2026-03", "2026-04"], "2026-01", ["2024-11", "2024-12"], ["2025-02", "2025-03", "2025-04"]),
]

METRICS = {
    "member_ebike_share": lambda m: m["member_ebike_share"],
    "casual_ebike_share": lambda m: m["casual_ebike_share"],
    "member_over15_ebike_minus_classic": lambda m: (
        m["duration_share_over_15min"]["member|electric_bike"]
        - m["duration_share_over_15min"]["member|classic_bike"]
    ),
    "member_classic_rides_per_day": lambda m: (
        m["rides_by_group"]["member|classic_bike"] / m["days_in_month"]
    ),
    "member_ebike_rides_per_day": lambda m: (
        m["rides_by_group"]["member|electric_bike"] / m["days_in_month"]
    ),
}


def mean(months, key, fn):
    vals = [fn(months[k]) for k in key if k in months]
    return sum(vals) / len(vals) if vals else None


def main() -> None:
    d = json.loads(SRC.read_text())
    months = d["months"]
    out_events = []
    for rid, eff, pre, post, frac, yoy_pre, yoy_post in EVENTS:
        missing = [k for k in pre + post if k not in months]
        ev = {"registry_id": rid, "effective": eff,
              "pre_months": pre, "post_months": post,
              "fractional_month_excluded_in_sensitivity": frac,
              "missing_months": missing}
        if missing:
            ev["status"] = "BLOCKED-COVERAGE"
            out_events.append(ev)
            continue
        contrasts = {}
        for name, fn in METRICS.items():
            pre_m, post_m = mean(months, pre, fn), mean(months, post, fn)
            raw = post_m - pre_m
            row = {"pre": round(pre_m, 6), "post": round(post_m, 6),
                   "raw_change": round(raw, 6)}
            if yoy_pre:
                ypre, ypost = mean(months, yoy_pre, fn), mean(months, yoy_post, fn)
                row["yoy_reference_change"] = round(ypost - ypre, 6)
                row["diff_vs_treated_baseline"] = round(raw - (ypost - ypre), 6)
            contrasts[name] = row
        ev["status"] = "EXECUTED-DESCRIPTIVE"
        ev["contrasts"] = contrasts
        ev["covariates"] = {
            "weather_central_park": {k: d["weather_central_park"]["data"].get(k)
                                     for k in pre + [frac] + post
                                     if k in d.get("weather_central_park", {}).get("data", {})},
            "operating_report_supply": {k: d["operating_report_supply"]["reports"].get(k)
                                        for k in pre + [frac] + post
                                        if k in d.get("operating_report_supply", {}).get("reports", {})},
        }
        out_events.append(ev)

    out = {
        "registry_ids": ["A13", "A14", "A15", "A16", "A17"],
        "coverage_notes": {
            "A13": "single-month pre window (2023-12, holiday season); YoY reference shares the same single-December structure (2022-12 pre, 2023-02..04 post) - symmetric holiday noise, still noisy",
            "A14": "YoY reference 2023-05..06 pre, 2023-08..09 post, from the annual 2023 zip's nested members",
        },
        "design": "docs/price-usage-design.md",
        "limits": [
            "System-wide price changes: no untreated control; YoY reference months are treated baselines (Jan 2025 event), not controls.",
            "member_casual is ride-time status, not plan identity: the 2026-01-28 annual-fee margin (A17) is not separately identifiable from the 2026-01-05 rate change at monthly resolution.",
            "Fractional treatment months (event months) excluded from pre/post means.",
            "Descriptive associations at monthly resolution; no inference intervals reported (too few months); supply grew over the window - read levels beside shares.",
            "A15 window overlaps the congestion-pricing launch week (E2) - entanglement noted in the registry.",
        ],
        "events": out_events,
    }
    DEST.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {DEST}")


if __name__ == "__main__":
    main()
