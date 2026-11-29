"""Static interactive HTML dashboard generator for NYC Commute & Value Atlas.

Generates a completely self-contained, zero-CDN `docs/index.html` with:
- Pre-rendered inline SVG scatter plot (Composite Score vs Median 1BR Rent,
  OLS fair-value regression line, and Pareto frontier envelope).
- Client-side Work Hub selector (4 major NYC hubs with +5 min/transfer penalty),
  live weight sliders (Transit Reliability, Street Quietness, Bike Access,
  Commute Speed), Max Median Rent and Max Effective Commute filters, plus borough
  toggles that recompute scores, OLS regression, and Pareto dominance identically to `scoring.py`.
- Sortable 12-column neighborhood scorecard table with client-side CSV export and
  full methodology & provenance notes.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import statistics
from pathlib import Path
from typing import Any, Sequence

from .scoring import (
    BIKE_DENSITY_WEIGHT,
    BIKE_DOCK_AVAIL_WEIGHT,
    DEFAULT_HUB,
    TRANSFER_PENALTY_MIN,
    TRANSIT_INCIDENTS_WEIGHT,
    TRANSIT_WAIT_WEIGHT,
    WORK_HUB_LABELS,
    WORK_HUBS,
    AtlasResult,
    ScoredNeighborhood,
    ScoreWeights,
    score_atlas,
)

BOROUGH_COLORS: dict[str, str] = {
    "Manhattan": "#234b7a",
    "Brooklyn": "#176b53",
    "Queens": "#c47a1c",
    "Bronx": "#b54534",
}

DEFAULT_FIXTURE_PATH = Path("data/fixtures/nyc_neighborhoods_benchmark.json")
DEFAULT_OUTPUT_PATH = Path("docs/index.html")


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _safe_json_for_script(obj: object) -> str:
    """Serialize JSON safely for embedding inside an HTML <script> element."""
    raw = json.dumps(obj, ensure_ascii=True, separators=(",", ":"))
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _fmt_currency(value: float) -> str:
    return f"${round(value):,}"


def _fmt_signed_currency(value: float) -> str:
    rounded = round(value)
    if rounded < 0:
        return f"-${abs(rounded):,}"
    if rounded > 0:
        return f"+${rounded:,}"
    return "$0"


def _clip_ols_segment(
    intercept: float,
    slope: float,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
) -> tuple[float, float, float, float] | None:
    """Clip y = intercept + slope * x against plot box [x_min, x_max] x [y_min, y_max]."""
    pts: list[tuple[float, float]] = []
    eps = 1e-9
    for x in (x_min, x_max):
        y = intercept + slope * x
        if y_min - eps <= y <= y_max + eps:
            pts.append((x, max(y_min, min(y_max, y))))
    if abs(slope) > eps:
        for y in (y_min, y_max):
            x = (y - intercept) / slope
            if x_min - eps <= x <= x_max + eps:
                pts.append((max(x_min, min(x_max, x)), y))

    unique: list[tuple[float, float]] = []
    for px, py in pts:
        if not any(abs(px - ux) < 1e-6 and abs(py - uy) < 1e-6 for ux, uy in unique):
            unique.append((px, py))
    if len(unique) < 2:
        return None
    unique.sort(key=lambda pair: (pair[0], pair[1]))
    return unique[0][0], unique[0][1], unique[-1][0], unique[-1][1]


def render_scatter_svg(result: AtlasResult) -> str:
    """Pre-render the inline SVG scatter plot with OLS fair-value line & Pareto frontier."""
    width, height = 820, 460
    pad_l, pad_r, pad_t, pad_b = 74, 34, 34, 56
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    items = result.scored
    if not items:
        return (
            f'<svg id="scatter-svg" viewBox="0 0 {width} {height}" role="img" '
            'aria-label="Median rent vs composite livability scatter plot">'
            '<text x="410" y="230" text-anchor="middle" class="empty-msg">'
            "No neighborhoods match the active filters."
            "</text></svg>"
        )

    xs = [s.composite_score for s in items]
    ys = [s.record.median_asking_rent_usd for s in items]
    x_lo = max(0.0, math.floor((min(xs) - 6.0) / 10.0) * 10.0)
    x_hi = min(100.0, math.ceil((max(xs) + 6.0) / 10.0) * 10.0)
    if x_hi - x_lo < 20.0:
        x_lo, x_hi = 0.0, 100.0

    y_lo = max(0.0, math.floor((min(ys) - 250.0) / 500.0) * 500.0)
    y_hi = math.ceil((max(ys) + 300.0) / 500.0) * 500.0
    if y_hi - y_lo < 1000.0:
        y_hi = y_lo + 1000.0

    def sx(val: float) -> float:
        return pad_l + ((val - x_lo) / (x_hi - x_lo)) * plot_w

    def sy(val: float) -> float:
        return pad_t + plot_h - ((val - y_lo) / (y_hi - y_lo)) * plot_h

    parts: list[str] = [
        f'<svg id="scatter-svg" viewBox="0 0 {width} {height}" role="img" '
        'aria-label="NYC neighborhoods scatter plot of median 1BR asking rent versus composite livability score">'
    ]

    # Plot frame background
    parts.append(
        f'<rect x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" '
        'rx="6" class="plot-bg" />'
    )

    # Horizontal gridlines (rent every $500)
    y_tick = y_lo
    while y_tick <= y_hi + 1e-6:
        py = sy(y_tick)
        parts.append(
            f'<line x1="{pad_l}" y1="{py:.1f}" x2="{pad_l + plot_w}" y2="{py:.1f}" class="grid-line" />'
        )
        parts.append(
            f'<text x="{pad_l - 10}" y="{py + 4:.1f}" text-anchor="end" class="axis-tick">'
            f"{_fmt_currency(y_tick)}</text>"
        )
        y_tick += 500.0

    # Vertical gridlines (score every 10 pts)
    x_tick = x_lo
    while x_tick <= x_hi + 1e-6:
        px = sx(x_tick)
        parts.append(
            f'<line x1="{px:.1f}" y1="{pad_t}" x2="{px:.1f}" y2="{pad_t + plot_h}" class="grid-line" />'
        )
        parts.append(
            f'<text x="{px:.1f}" y="{pad_t + plot_h + 20}" text-anchor="middle" class="axis-tick">'
            f"{int(round(x_tick))}</text>"
        )
        x_tick += 10.0

    # Quadrant guidance annotations
    parts.append(
        f'<text x="{pad_l + 12}" y="{pad_t + 20}" class="zone-label zone-premium">'
        "ABOVE FAIR VALUE · RENT PREMIUM</text>"
    )
    parts.append(
        f'<text x="{pad_l + plot_w - 12}" y="{pad_t + plot_h - 12}" text-anchor="end" '
        'class="zone-label zone-value">BELOW FAIR VALUE · UNDERVALUED</text>'
    )

    # OLS fair-value regression line
    reg = result.regression
    if reg.n >= 2:
        seg = _clip_ols_segment(reg.intercept, reg.slope, x_lo, x_hi, y_lo, y_hi)
        if seg is not None:
            x1, y1, x2, y2 = seg
            parts.append(
                f'<line class="ols-line" x1="{sx(x1):.1f}" y1="{sy(y1):.1f}" '
                f'x2="{sx(x2):.1f}" y2="{sy(y2):.1f}" />'
            )

    # Pareto frontier polyline (ordered by ascending rent)
    pareto_pts = sorted(
        (s for s in items if s.is_pareto),
        key=lambda s: (s.record.median_asking_rent_usd, s.composite_score),
    )
    if len(pareto_pts) >= 2:
        coords = " ".join(
            f"{sx(s.composite_score):.1f},{sy(s.record.median_asking_rent_usd):.1f}"
            for s in pareto_pts
        )
        parts.append(f'<polyline class="pareto-line" points="{coords}" />')

    # Vertical residual drop lines for Pareto points (visualizing dollar savings vs OLS)
    for s in pareto_pts:
        px = sx(s.composite_score)
        py_act = sy(s.record.median_asking_rent_usd)
        py_exp = sy(max(y_lo, min(y_hi, s.expected_rent_usd)))
        parts.append(
            f'<line class="residual-guide" x1="{px:.1f}" y1="{py_act:.1f}" '
            f'x2="{px:.1f}" y2="{py_exp:.1f}" />'
        )

    # Neighborhood points
    for s in items:
        px = sx(s.composite_score)
        py = sy(s.record.median_asking_rent_usd)
        color = BOROUGH_COLORS.get(s.record.borough, "#445566")
        radius = 7.2 if s.is_pareto else 5.6
        aria = (
            f"{s.record.name} ({s.record.borough}): composite {s.composite_score:.1f}, "
            f"rent {_fmt_currency(s.record.median_asking_rent_usd)}, "
            f"residual {_fmt_signed_currency(s.rent_residual_usd)}"
        )
        pareto_cls = " is-pareto" if s.is_pareto else ""
        parts.append(
            f'<g class="point-node{pareto_cls}" data-id="{_esc(s.record.id)}" '
            f'tabindex="0" role="button" aria-label="{_esc(aria)}">'
        )
        if s.is_pareto:
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{radius + 4.2:.1f}" class="pareto-ring" />'
            )
        parts.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{radius:.1f}" '
            f'fill="{color}" class="point-dot" />'
        )
        if s.is_pareto or s.rank <= 3 or s.value_rank <= 3:
            anchor = "end" if px > pad_l + plot_w - 115 else "start"
            dx = -11 if anchor == "end" else 11
            dy = -9 if py > pad_t + 36 else 14
            parts.append(
                f'<text x="{px + dx:.1f}" y="{py + dy:.1f}" text-anchor="{anchor}" '
                f'class="point-label{" pareto-label" if s.is_pareto else ""}">'
                f"{_esc(s.record.name)}</text>"
            )
        parts.append("</g>")

    # Axis titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{height - 12}" text-anchor="middle" '
        'class="axis-title">Composite Livability Score (0–100 · higher is better)</text>'
    )
    parts.append(
        f'<text x="20" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 20 {pad_t + plot_h / 2:.1f})" class="axis-title">'
        "Median 1BR Asking Rent ($/mo)</text>"
    )

    parts.append("</svg>")
    return "\n".join(parts)


def _render_table_rows(scored: Sequence[ScoredNeighborhood]) -> str:
    rows: list[str] = []
    for s in scored:
        rec = s.record
        b_color = BOROUGH_COLORS.get(rec.borough, "#445566")
        lines_html = "".join(
            f'<span class="line-pill">{_esc(ln)}</span>' for ln in rec.subway_lines[:5]
        )
        if len(rec.subway_lines) > 5:
            lines_html += f'<span class="line-pill line-more">+{len(rec.subway_lines) - 5}</span>'

        res_cls = "res-good" if s.rent_residual_usd <= -50 else (
            "res-bad" if s.rent_residual_usd >= 50 else "res-flat"
        )
        pareto_html = (
            '<span class="pareto-badge">Best Value</span>'
            if s.is_pareto
            else '<span class="muted-dash">—</span>'
        )
        commute_sub = (
            f"{s.commute_minutes}m · direct"
            if s.commute_transfers == 0
            else f"{s.commute_minutes}m + {s.commute_transfers} xfer"
        )
        commute_title = (
            f"{s.commute_minutes}m raw + {s.commute_transfers} transfer(s) "
            f"({round(s.effective_commute_min)}m effective)"
        )
        rows.append(
            f'<tr data-id="{_esc(rec.id)}" class="{"pareto-row" if s.is_pareto else ""}">'
            f'<td class="num rank-cell">{s.rank}</td>'
            f'<td class="name-cell"><div class="nb-name">{_esc(rec.name)}</div>'
            f'<div class="line-row">{lines_html}</div></td>'
            f'<td><span class="borough-tag"><span class="b-dot" style="background:{b_color}"></span>'
            f"{_esc(rec.borough)}</span></td>"
            f'<td class="num" title="Wait assessment {rec.mta_wait_assessment_pct:.1f}% · {rec.mta_incidents_per_10k:.1f} incidents/10k">'
            f'<div class="bar-cell"><span>{s.transit_score:.1f}</span>'
            f'<span class="mini-bar"><i style="width:{s.transit_score:.1f}%"></i></span></div></td>'
            f'<td class="num" title="{rec.nyc311_per_1k_pop:.1f} 311 complaints/1k (noise {rec.nyc311_noise_per_1k:.1f}, heat {rec.nyc311_heat_per_1k:.1f}, constr {rec.nyc311_construction_per_1k:.1f})">'
            f'<div class="bar-cell"><span>{s.street_score:.1f}</span>'
            f'<span class="mini-bar"><i style="width:{s.street_score:.1f}%"></i></span></div></td>'
            f'<td class="num" title="Dock uptime {rec.citibike_dock_avail_pct:.1f}% · {rec.citibike_stations_per_sqkm:.1f} stations/km2">'
            f'<div class="bar-cell"><span>{s.bike_score:.1f}</span>'
            f'<span class="mini-bar"><i style="width:{s.bike_score:.1f}%"></i></span></div></td>'
            f'<td class="num" title="{_esc(commute_title)}">'
            f'<div class="bar-cell"><span>{s.commute_score:.1f}</span>'
            f'<span class="mini-bar"><i style="width:{s.commute_score:.1f}%"></i></span></div></td>'
            f'<td class="num comp-cell">{s.composite_score:.1f}</td>'
            f'<td class="num rent-cell">{_fmt_currency(rec.median_asking_rent_usd)}</td>'
            f'<td class="num"><span class="res-pill {res_cls}">{_fmt_signed_currency(s.rent_residual_usd)}</span>'
            f'<span class="res-sub">({-s.value_surplus_pct:+.1f}%)</span></td>'
            f'<td class="num" title="{_esc(commute_title)}"><strong>{round(s.effective_commute_min)}m</strong>'
            f'<span class="res-sub">{commute_sub}</span></td>'
            f'<td class="center">{pareto_html}</td>'
            "</tr>"
        )
    return "\n".join(rows)


def _render_sources_rows(sources: Sequence[dict[str, object]]) -> str:
    rows: list[str] = []
    for src in sources:
        name = _esc(src.get("name", ""))
        portal = _esc(src.get("portal", ""))
        rid = _esc(src.get("resource_id", ""))
        endpoint = str(src.get("endpoint", ""))
        metric = _esc(src.get("metric", ""))
        safe_href = _esc(endpoint) if endpoint.startswith("https://") else "#"
        rows.append(
            "<tr>"
            f"<td><strong>{name}</strong></td>"
            f"<td>{portal}</td>"
            f'<td><code>{rid}</code></td>'
            f'<td><code>{metric}</code></td>'
            f'<td><a href="{safe_href}" target="_blank" rel="noopener noreferrer">Endpoint</a></td>'
            "</tr>"
        )
    return "\n".join(rows)


def load_bike_october_summary(results_dir: Path | str = Path("results")
                              ) -> dict[str, Any] | None:
    """Load the committed October 2026 Citi Bike usage-x-price results, when present.

    Returns None (section omitted) when the files are missing or malformed,
    so fixture-based unit tests and fresh clones without results stay stable.
    """
    results_dir = Path(results_dir)
    cost_path = results_dir / "tripdata_202610_cost.json"
    flow_path = results_dir / "tripdata_202610_flow_normalized.json"
    if not cost_path.exists():
        return None
    try:
        cost = json.loads(cost_path.read_text())
        summary: dict[str, Any] = {"cost": cost}
        if flow_path.exists():
            flow = json.loads(flow_path.read_text())
            summary["flow"] = flow
        return summary
    except (json.JSONDecodeError, OSError):
        return None


def _money2(v: object) -> str:
    try:
        return f"${float(v):,.2f}"
    except (TypeError, ValueError):
        return "-"


def _pct(v: object, digits: int = 1) -> str:
    try:
        return f"{float(v) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "-"


def _render_bike_october_section(summary: dict[str, Any]) -> str:
    """Static dashboard section: October 2026 Citi Bike usage x price.

    All values come from committed results JSONs (generated by
    nyc_atlas.bike_cost / bike_flow); every string is escaped.
    """
    cost = summary["cost"]
    totals = cost.get("totals", {})
    groups = cost.get("groups", {})
    subway = cost.get("subway_comparison", {})

    group_rows = []
    for gname in ("member|classic_bike", "member|electric_bike",
                  "casual|classic_bike", "casual|electric_bike"):
        g = groups.get(gname)
        if not g:
            continue
        rider, bike = gname.split("|")
        bike_label = "e-bike" if bike == "electric_bike" else "classic"
        label = f"{rider.title()} · {bike_label}"
        group_rows.append(
            f"<tr><td>{_esc(label)}</td>"
            f'<td class="num">{int(g.get("rides", 0)):,}</td>'
            f'<td class="num">{_money2(g.get("member_cost_mean"))}</td>'
            f'<td class="num">{_money2(g.get("casual_cost_mean"))}</td>'
            f'<td class="num">{_pct(g.get("own_plan_le_subway_share"))}</td></tr>')

    hoods = [(n, h) for n, h in cost.get("neighborhoods", {}).items()
             if n not in ("OUTSIDE_ATLAS_NEIGHBORHOODS", "UNKNOWN")]
    hoods.sort(key=lambda kv: kv[1].get("own_plan_fees_mean", 0), reverse=True)
    hood_rows = []
    for name, h in hoods[:5]:
        hood_rows.append(
            f"<tr><td>{_esc(name)}</td>"
            f'<td class="num">{int(h.get("rides", 0)):,}</td>'
            f'<td class="num">{_money2(h.get("own_plan_fees_mean"))}</td>'
            f'<td class="num">{_pct(h.get("ebike_share"), 0)}</td></tr>')

    flow_bits = ""
    flow = summary.get("flow") or {}
    top = flow.get("top_turnover") or []
    if top:
        items = ", ".join(
            f"{_esc(v.get('name', '?'))} ~{float(v.get('rides_per_dock_day', 0)):.1f}"
            for v in top[:3])
        flow_bits = (" Highest dock turnover (one-shot GBFS capacity read): "
                     f"{items} rides/dock/day.")

    outside = cost.get("neighborhoods", {}).get("OUTSIDE_ATLAS_NEIGHBORHOODS", {})
    outside_share = ""
    if totals.get("rides") and outside.get("rides"):
        share_txt = _pct(float(outside["rides"]) / float(totals["rides"]), 0)
        outside_share = (f"{share_txt} of rides start outside the curated "
                         f"atlas neighborhoods.")

    rides_txt = f"{int(totals.get('rides', 0)):,}"
    fees_txt = _money2(totals.get("own_plan_fees_total_usd"))
    subway_fare = _money2(subway.get("base_fare_usd"))
    subway_ver = _esc(subway.get("verified", "unknown"))
    fare_ver = _esc(cost.get("fare_verified", ""))
    group_html = "".join(group_rows)
    hood_html = "".join(hood_rows)

    return f"""
  <section aria-label="Citi Bike October 2026 usage and price">
    <div class="section-head">
      <h2>Citi Bike, October 2026: Usage &times; Price</h2>
      <span class="meta-pill">marginal counterfactual pricing &middot; not revenue</span>
    </div>
    <div class="method-grid">
      <div class="panel">
        <h2>What October rides cost under 2026 fares</h2>
        <p class="panel-sub">{rides_txt} published rides re-priced
        per ride from tripdata durations (per-minute fees rounded up; member e-bike
        capped at $5.40 for &le;45-min rides touching Manhattan). Own-plan marginal
        fees total {fees_txt}. Membership fixed
        fee is not amortised; NJ rates, day-pass grouping and Bike Angels credits are
        not modeled, so this is counterfactual pricing, not revenue.</p>
        <div class="table-wrap">
          <table class="sources-table">
            <thead><tr><th>Rider &middot; bike</th><th class="num">Rides</th><th class="num">Member mean</th><th class="num">Casual mean</th><th class="num">&le; subway fare</th></tr></thead>
            <tbody>{group_html}</tbody>
          </table>
        </div>
      </div>
      <div class="panel">
        <h2>Against the subway &amp; across neighborhoods</h2>
        <p class="panel-sub">Share of rides whose marginal own-plan fee beats one MTA
        base fare ({subway_fare}, mta.info verified
        {subway_ver}); ignores transfers, trip length
        and the OMNY weekly cap. Fares verified {fare_ver}
        on citibikenyc.com took effect January 2026, so they are the fares October
        riders faced.{flow_bits}</p>
        <div class="table-wrap">
          <table class="sources-table">
            <thead><tr><th>Start neighborhood</th><th class="num">Rides</th><th class="num">Own-plan mean</th><th class="num">e-bike share</th></tr></thead>
            <tbody>{hood_html}</tbody>
          </table>
        </div>
        <p class="panel-sub" style="margin-bottom:0;">Top 5 curated neighborhoods by
        own-plan mean. {_esc(outside_share)} Dock empty/full availability is not
        sampled (collector deliberately off), so nothing here speaks to whether a
        bike was findable at a given moment.</p>
      </div>
    </div>
  </section>
"""


def render_dashboard_html(result: AtlasResult, bike_summary: dict[str, Any] | None = None) -> str:
    """Build the complete self-contained interactive HTML page for `result`."""
    rents = [s.record.median_asking_rent_usd for s in result.scored]
    med_rent = statistics.median(rents) if rents else 0.0
    max_cohort_rent = max(
        (r.median_asking_rent_usd for r in result.all_records), default=5000.0
    )
    min_cohort_rent = min(
        (r.median_asking_rent_usd for r in result.all_records), default=1800.0
    )
    slider_rent_min = int(math.floor(min_cohort_rent / 50.0) * 50)
    slider_rent_max = int(math.ceil(max_cohort_rent / 50.0) * 50)
    initial_max_rent = result.max_rent_usd if result.max_rent_usd is not None else slider_rent_max
    slider_rent_min = min(slider_rent_min, 50 * math.floor(initial_max_rent / 50))
    slider_rent_max = max(slider_rent_max, 50 * math.ceil(initial_max_rent / 50))
    # A range input snaps an off-step value on first paint. Preserve a custom build's
    # exact cutoff while keeping the regular increments for standard builds.
    rent_step = 50 if initial_max_rent % 50 == 0 else "any"
    rent_label = f"${initial_max_rent:,.2f}".rstrip("0").rstrip(".")

    best_bargain = (
        min(result.scored, key=lambda s: s.rent_residual_usd) if result.scored else None
    )
    best_bargain_label = (
        f"{best_bargain.record.name} ({_fmt_signed_currency(best_bargain.rent_residual_usd)}/mo)"
        if best_bargain
        else "—"
    )
    bike_section = (_render_bike_october_section(bike_summary)
                    if bike_summary else "")

    w_t, w_s, w_b, w_c = result.weights.normalized()
    w_t_pct = round(w_t * 100)
    w_s_pct = round(w_s * 100)
    w_b_pct = round(w_b * 100)
    w_c_pct = round(w_c * 100)

    all_eff = [
        r.effective_commute_min(h, result.transfer_penalty_min)
        for r in result.all_records
        for h in WORK_HUBS
    ]
    min_eff = min(all_eff, default=10.0)
    max_eff = max(all_eff, default=65.0)
    slider_commute_min = max(5, int(math.floor(min_eff / 5.0) * 5))
    slider_commute_max = max(slider_commute_min + 5, int(math.ceil(max_eff / 5.0) * 5))
    if result.max_commute_min is not None:
        slider_commute_min = min(slider_commute_min, int(math.floor(result.max_commute_min)))
        slider_commute_max = max(slider_commute_max, int(math.ceil(result.max_commute_min)))
    initial_max_commute = (
        result.max_commute_min
        if result.max_commute_min is not None
        else slider_commute_max
    )
    commute_step = 1 if initial_max_commute % 1 == 0 else "any"

    hub_options_html = "".join(
        f'<option value="{_esc(hub_id)}"{" selected" if hub_id == result.hub else ""}>'
        f"{_esc(WORK_HUB_LABELS[hub_id])}</option>"
        for hub_id in WORK_HUBS
    )

    embedded_payload = {
        "provenance": result.provenance,
        "provenance_badge": result.provenance_badge,
        "snapshot_date": result.snapshot_date,
        "bounds": result.bounds.to_dict(),
        "borough_colors": BOROUGH_COLORS,
        "work_hubs": [
            {"id": hub_id, "label": WORK_HUB_LABELS[hub_id]} for hub_id in WORK_HUBS
        ],
        "constants": {
            "transit_wait_weight": TRANSIT_WAIT_WEIGHT,
            "transit_incidents_weight": TRANSIT_INCIDENTS_WEIGHT,
            "bike_dock_avail_weight": BIKE_DOCK_AVAIL_WEIGHT,
            "bike_density_weight": BIKE_DENSITY_WEIGHT,
            "transfer_penalty_min": result.transfer_penalty_min,
        },
        "defaults": {
            "transit": w_t_pct,
            "street": w_s_pct,
            "bike": w_b_pct,
            "commute": w_c_pct,
            "hub": result.hub,
            "max_rent": initial_max_rent,
            "max_commute": initial_max_commute,
            "commute_min": slider_commute_min,
            "commute_max": slider_commute_max,
        },
        "records": [r.to_dict() for r in result.all_records],
    }

    svg_html = render_scatter_svg(result)
    table_rows_html = _render_table_rows(result.scored)
    sources_rows_html = _render_sources_rows(result.sources)
    borough_legend_html = "".join(
        f'<span class="legend-item"><span class="b-dot" style="background:{color}"></span>{_esc(b)}</span>'
        for b, color in BOROUGH_COLORS.items()
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Interactive NYC neighborhood commute time & transfer penalties across 4 work hubs, transit reliability, 311 street quietness, Citi Bike access, and 1BR asking-rent fair-value atlas.">
<title>NYC Commute &amp; Value Atlas · 4-Hub Commutes, Livability &amp; Rent Fair Value</title>
<style>
  :root {{
    color-scheme: light;
    --plane: #f9f9f7;
    --surface: #fcfcfb;
    --surface-2: #f2f1ec;
    --ink: #0b0b0b;
    --ink-2: #52514e;
    --muted: #76746e;
    --rule: #e1e0d9;
    --border: rgba(11, 11, 11, 0.11);
    --accent: #163e33;
    --accent-2: #1d5e4c;
    --accent-soft: #e6f0ec;
    --link: #1f64b5;
    --good: #146c43;
    --good-bg: #e7f5ee;
    --bad: #a62b22;
    --bad-bg: #fbeaea;
    --ols: #334155;
    --pareto: #166534;
    --shadow: 0 1px 2px rgba(0, 0, 0, 0.04), 0 6px 20px rgba(0, 0, 0, 0.04);
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      color-scheme: dark;
      --plane: #0f100f;
      --surface: #171817;
      --surface-2: #202220;
      --ink: #f5f5f2;
      --ink-2: #c5c4bc;
      --muted: #93918a;
      --rule: #2c2d2a;
      --border: rgba(255, 255, 255, 0.12);
      --accent: #4fb396;
      --accent-2: #6bc6ab;
      --accent-soft: rgba(79, 179, 150, 0.14);
      --link: #68a7f5;
      --good: #4ade80;
      --good-bg: rgba(74, 222, 128, 0.14);
      --bad: #f87171;
      --bad-bg: rgba(248, 113, 113, 0.14);
      --ols: #cbd5e1;
      --pareto: #4ade80;
      --shadow: 0 2px 12px rgba(0, 0, 0, 0.35);
    }}
  }}
  :root[data-theme="dark"] {{
    color-scheme: dark;
    --plane: #0f100f;
    --surface: #171817;
    --surface-2: #202220;
    --ink: #f5f5f2;
    --ink-2: #c5c4bc;
    --muted: #93918a;
    --rule: #2c2d2a;
    --border: rgba(255, 255, 255, 0.12);
    --accent: #4fb396;
    --accent-2: #6bc6ab;
    --accent-soft: rgba(79, 179, 150, 0.14);
    --link: #68a7f5;
    --good: #4ade80;
    --good-bg: rgba(74, 222, 128, 0.14);
    --bad: #f87171;
    --bad-bg: rgba(248, 113, 113, 0.14);
    --ols: #cbd5e1;
    --pareto: #4ade80;
    --shadow: 0 2px 12px rgba(0, 0, 0, 0.35);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--plane);
    color: var(--ink);
    font: 15.5px/1.58 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  a {{ color: var(--link); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .wrap {{ max-width: 1180px; margin: 0 auto; padding: 0 20px 80px; }}
  header.mast {{
    padding: 36px 0 24px;
    border-bottom: 1px solid var(--rule);
    margin-bottom: 24px;
  }}
  .mast-top {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 12px;
  }}
  .badge-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
  .prov-badge {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    font-weight: 600;
    letter-spacing: 0.01em;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--accent-soft);
    color: var(--accent);
    border: 1px solid color-mix(in srgb, var(--accent) 28%, transparent);
  }}
  .prov-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent);
  }}
  .meta-pill {{
    font-size: 12.5px;
    color: var(--muted);
    padding: 3px 9px;
    border-radius: 999px;
    border: 1px solid var(--rule);
    background: var(--surface);
  }}
  .theme-btn {{
    font: inherit;
    font-size: 12.5px;
    font-weight: 500;
    color: var(--ink-2);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 5px 11px;
    cursor: pointer;
  }}
  .theme-btn:hover {{ border-color: var(--accent); color: var(--ink); }}
  h1 {{
    font-family: Georgia, "Iowan Old Style", "Times New Roman", serif;
    font-size: clamp(28px, 4vw, 42px);
    line-height: 1.12;
    letter-spacing: -0.02em;
    margin: 0 0 10px;
    font-weight: 600;
  }}
  .lead {{
    color: var(--ink-2);
    max-width: 76ch;
    margin: 0;
    font-size: 16px;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 12px;
    margin-bottom: 22px;
  }}
  .kpi {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: var(--shadow);
  }}
  .kpi-label {{
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin-bottom: 4px;
  }}
  .kpi-val {{
    font-size: 22px;
    font-weight: 650;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.01em;
  }}
  .kpi-sub {{
    font-size: 12.5px;
    color: var(--ink-2);
    margin-top: 2px;
    font-variant-numeric: tabular-nums;
  }}
  .workbench {{
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 18px;
    align-items: start;
    margin-bottom: 28px;
  }}
  @media (max-width: 960px) {{
    .workbench {{ grid-template-columns: 1fr; }}
  }}
  .panel {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px 20px;
    box-shadow: var(--shadow);
  }}
  .panel h2 {{
    font-size: 16px;
    font-weight: 650;
    margin: 0 0 4px;
    letter-spacing: -0.01em;
  }}
  .panel-sub {{
    font-size: 13px;
    color: var(--muted);
    margin: 0 0 14px;
  }}
  .control-group {{ margin-bottom: 14px; }}
  .control-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 13.5px;
    font-weight: 560;
    margin-bottom: 4px;
  }}
  .control-val {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12.5px;
    color: var(--accent);
    font-variant-numeric: tabular-nums;
  }}
  .control-hint {{
    font-size: 12px;
    color: var(--muted);
    margin-top: 2px;
  }}
  input[type="range"] {{
    width: 100%;
    accent-color: var(--accent);
    cursor: pointer;
    margin: 2px 0;
  }}
  select.hub-select {{
    width: 100%;
    font: inherit;
    font-size: 13.5px;
    font-weight: 560;
    padding: 7px 10px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--ink);
    cursor: pointer;
  }}
  select.hub-select:hover, select.hub-select:focus {{
    border-color: var(--accent);
    outline: none;
  }}
  .table-actions {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }}
  .action-btn {{
    font: inherit;
    font-size: 12.5px;
    font-weight: 600;
    color: #fff;
    background: var(--accent);
    border: 1px solid var(--accent);
    border-radius: 8px;
    padding: 5px 11px;
    cursor: pointer;
    transition: filter 0.12s;
  }}
  .action-btn:hover {{ filter: brightness(1.08); }}
  .preset-row, .borough-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 8px;
  }}
  .chip-btn {{
    font: inherit;
    font-size: 12px;
    font-weight: 550;
    padding: 4px 9px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--ink-2);
    cursor: pointer;
    transition: border-color 0.12s, background 0.12s, color 0.12s;
  }}
  .chip-btn:hover {{ border-color: var(--accent); color: var(--ink); }}
  .chip-btn.active {{
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
  }}
  .weight-warn {{
    display: none;
    font-size: 12px;
    color: var(--bad);
    background: var(--bad-bg);
    border-radius: 8px;
    padding: 6px 9px;
    margin-bottom: 10px;
  }}
  .divider {{ border: 0; border-top: 1px solid var(--rule); margin: 14px 0; }}
  .chart-header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .legend-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    font-size: 12.5px;
    color: var(--ink-2);
    margin-bottom: 8px;
  }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 5px; }}
  .b-dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .legend-line {{
    width: 18px;
    height: 0;
    display: inline-block;
    border-top: 2px solid var(--ols);
  }}
  .legend-pareto {{
    width: 18px;
    height: 0;
    display: inline-block;
    border-top: 2px dashed var(--pareto);
  }}
  .svg-shell {{ position: relative; }}
  #scatter-svg {{ width: 100%; height: auto; display: block; overflow: visible; }}
  .plot-bg {{ fill: var(--surface-2); stroke: var(--rule); stroke-width: 1; }}
  .grid-line {{ stroke: var(--rule); stroke-width: 1; stroke-dasharray: 2 3; }}
  .axis-tick {{ fill: var(--muted); font-size: 11.5px; font-variant-numeric: tabular-nums; }}
  .axis-title {{ fill: var(--ink-2); font-size: 12.5px; font-weight: 600; }}
  .zone-label {{ font-size: 10.5px; font-weight: 650; letter-spacing: 0.06em; opacity: 0.72; }}
  .zone-premium {{ fill: var(--bad); }}
  .zone-value {{ fill: var(--good); }}
  .ols-line {{ stroke: var(--ols); stroke-width: 2; stroke-opacity: 0.85; }}
  .pareto-line {{ fill: none; stroke: var(--pareto); stroke-width: 2; stroke-dasharray: 6 4; stroke-opacity: 0.85; }}
  .residual-guide {{ stroke: var(--pareto); stroke-width: 1; stroke-dasharray: 2 3; stroke-opacity: 0.45; }}
  .point-node {{ cursor: pointer; outline: none; }}
  .point-dot {{ stroke: var(--surface); stroke-width: 1.5; transition: r 0.12s; }}
  .pareto-ring {{ fill: none; stroke: var(--pareto); stroke-width: 1.8; }}
  .point-node:hover .point-dot, .point-node:focus .point-dot, .point-node.selected .point-dot {{
    stroke: var(--ink);
    stroke-width: 2.2;
  }}
  .point-label {{ fill: var(--ink-2); font-size: 11px; font-weight: 500; pointer-events: none; }}
  .pareto-label {{ fill: var(--ink); font-weight: 650; }}
  .empty-msg {{ fill: var(--muted); font-size: 14px; }}
  .tooltip {{
    position: absolute;
    pointer-events: none;
    z-index: 15;
    min-width: 235px;
    max-width: 290px;
    background: var(--surface);
    color: var(--ink);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.16);
    font-size: 12.5px;
    line-height: 1.45;
    opacity: 0;
    transform: translateY(4px);
    transition: opacity 0.12s, transform 0.12s;
  }}
  .tooltip.visible {{ opacity: 1; transform: translateY(0); }}
  .tt-title {{ font-weight: 700; font-size: 13.5px; margin-bottom: 2px; }}
  .tt-sub {{ color: var(--muted); font-size: 12px; margin-bottom: 6px; }}
  .tt-grid {{
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 2px 10px;
    font-variant-numeric: tabular-nums;
  }}
  .tt-note {{
    margin-top: 6px;
    padding-top: 6px;
    border-top: 1px solid var(--rule);
    color: var(--ink-2);
    font-size: 11.8px;
  }}
  .selected-detail {{
    margin-top: 12px;
    padding: 12px 14px;
    border-radius: 10px;
    background: var(--surface-2);
    border: 1px solid var(--rule);
    font-size: 13px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px 18px;
  }}
  .selected-detail strong {{ font-weight: 650; }}
  .section-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    margin: 28px 0 10px;
  }}
  .section-head h2 {{
    font-family: Georgia, "Iowan Old Style", serif;
    font-size: 22px;
    margin: 0;
    font-weight: 600;
  }}
  .table-wrap {{
    overflow-x: auto;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    box-shadow: var(--shadow);
  }}
  table.scorecard {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
    font-variant-numeric: tabular-nums;
  }}
  table.scorecard th, table.scorecard td {{
    padding: 10px 11px;
    border-bottom: 1px solid var(--rule);
    text-align: left;
    vertical-align: middle;
  }}
  table.scorecard th {{
    font-size: 11.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    background: var(--surface-2);
    white-space: nowrap;
    user-select: none;
  }}
  table.scorecard th.sortable {{ cursor: pointer; }}
  table.scorecard th.sortable:hover {{ color: var(--ink); }}
  table.scorecard th.sort-asc::after {{ content: " ▲"; font-size: 10px; color: var(--accent); }}
  table.scorecard th.sort-desc::after {{ content: " ▼"; font-size: 10px; color: var(--accent); }}
  table.scorecard tbody tr {{ cursor: pointer; transition: background 0.1s; }}
  table.scorecard tbody tr:hover {{ background: var(--surface-2); }}
  table.scorecard tbody tr.selected-row {{ background: var(--accent-soft); }}
  table.scorecard td.num, table.scorecard th.num {{ text-align: right; }}
  table.scorecard td.center, table.scorecard th.center {{ text-align: center; }}
  .nb-name {{ font-weight: 620; color: var(--ink); }}
  .line-row {{ display: flex; flex-wrap: wrap; gap: 3px; margin-top: 3px; }}
  .line-pill {{
    display: inline-block;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 10.5px;
    font-weight: 700;
    line-height: 1;
    padding: 2px 5px;
    border-radius: 4px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    color: var(--ink-2);
  }}
  .line-more {{ font-weight: 500; color: var(--muted); }}
  .borough-tag {{ display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }}
  .bar-cell {{ display: inline-flex; flex-direction: column; align-items: flex-end; gap: 3px; min-width: 56px; }}
  .mini-bar {{
    display: block;
    width: 54px;
    height: 4px;
    border-radius: 99px;
    background: var(--rule);
    overflow: hidden;
  }}
  .mini-bar i {{
    display: block;
    height: 100%;
    background: var(--accent-2);
    border-radius: 99px;
  }}
  .comp-cell {{ font-weight: 700; color: var(--ink); }}
  .rent-cell {{ font-weight: 600; }}
  .res-pill {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 6px;
    font-weight: 650;
    font-size: 12.5px;
  }}
  .res-good {{ color: var(--good); background: var(--good-bg); }}
  .res-bad {{ color: var(--bad); background: var(--bad-bg); }}
  .res-flat {{ color: var(--ink-2); background: var(--surface-2); }}
  .res-sub {{ display: block; font-size: 11px; color: var(--muted); margin-top: 2px; }}
  .pareto-badge {{
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.02em;
    padding: 3px 8px;
    border-radius: 999px;
    color: var(--good);
    background: var(--good-bg);
    border: 1px solid color-mix(in srgb, var(--good) 28%, transparent);
    white-space: nowrap;
  }}
  .muted-dash {{ color: var(--muted); }}
  .method-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
    gap: 16px;
    margin-top: 12px;
  }}
  .formula-box {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12.5px;
    background: var(--surface-2);
    border: 1px solid var(--rule);
    border-radius: 8px;
    padding: 9px 11px;
    margin: 8px 0;
    overflow-x: auto;
  }}
  table.sources-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
    margin-top: 10px;
  }}
  table.sources-table th, table.sources-table td {{
    padding: 8px 10px;
    border-bottom: 1px solid var(--rule);
    text-align: left;
  }}
  table.sources-table th {{
    font-size: 11.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
    background: var(--surface-2);
  }}
  .caveat-list {{ margin: 8px 0 0; padding-left: 18px; color: var(--ink-2); font-size: 13.5px; }}
  .caveat-list li {{ margin-bottom: 6px; }}
  footer {{
    margin-top: 40px;
    padding-top: 16px;
    border-top: 1px solid var(--rule);
    font-size: 13px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="mast">
    <div class="mast-top">
      <div class="badge-row">
        <span class="prov-badge"><span class="prov-dot"></span>{_esc(result.provenance_badge)}</span>
        <span class="meta-pill">Snapshot {_esc(result.snapshot_date)}</span>
        <span class="meta-pill">{len(result.all_records)} neighborhoods · 4 boroughs</span>
      </div>
      <button id="theme-toggle" class="theme-btn" type="button">Toggle theme</button>
    </div>
    <h1>NYC Commute &amp; Value Atlas</h1>
    <p class="lead">
      Where does New York City asking rent track day-to-day transit reliability, street quietness, bike-share access, and commute speed to your work hub — and which neighborhoods sit on the Pareto best-value frontier? Pick a work hub, drag weights or commute ceilings below to re-score, refit the OLS fair-value rent curve, and recompute the frontier live in your browser.
    </p>
  </header>

  <section class="kpi-grid" aria-label="Active cohort summary metrics">
    <div class="kpi">
      <div class="kpi-label">Active Cohort</div>
      <div class="kpi-val" id="kpi-count">{len(result.scored)} / {len(result.all_records)}</div>
      <div class="kpi-sub" id="kpi-weights">Weights: {w_t_pct}% / {w_s_pct}% / {w_b_pct}% / {w_c_pct}% · {_esc(result.hub_label)}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Median 1BR Asking Rent</div>
      <div class="kpi-val" id="kpi-med-rent">{_fmt_currency(med_rent)}</div>
      <div class="kpi-sub" id="kpi-rent-range">Range {_fmt_currency(min(rents) if rents else 0)} – {_fmt_currency(max(rents) if rents else 0)}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Fair-Value OLS Slope</div>
      <div class="kpi-val" id="kpi-slope">{_fmt_signed_currency(result.regression.slope)}/pt</div>
      <div class="kpi-sub" id="kpi-r2">R² = {result.regression.r_squared:.2f} · RMSE {_fmt_currency(result.regression.rmse)}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Pareto Frontier</div>
      <div class="kpi-val" id="kpi-pareto-count">{len(result.pareto_frontier)} neighborhoods</div>
      <div class="kpi-sub" id="kpi-bargain">Top bargain: {_esc(best_bargain_label)}</div>
    </div>
  </section>

  <section class="workbench" aria-label="Interactive scoring workbench">
    <aside class="panel">
      <h2>Priority Weights &amp; Filters</h2>
      <p class="panel-sub">Sub-scores stay anchored to the full 24-neighborhood cohort per work hub; OLS fair value and Pareto frontier refit live.</p>

      <div id="weight-warn" class="weight-warn" role="alert">
        All weights are zero — falling back to equal 25% / 25% / 25% / 25% weighting.
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="select-hub">Work Hub</label>
          <span class="control-val" id="val-hub-penalty">+{int(round(result.transfer_penalty_min))}m / xfer</span>
        </div>
        <select id="select-hub" class="hub-select" aria-label="Target NYC work hub">
          {hub_options_html}
        </select>
        <div class="control-hint">Recomputes transfer-adjusted commute speed (minutes + {int(round(result.transfer_penalty_min))}m per transfer)</div>
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="slider-transit">Transit Reliability</label>
          <span class="control-val" id="val-transit">{w_t_pct}%</span>
        </div>
        <input id="slider-transit" type="range" min="0" max="100" step="1" value="{w_t_pct}">
        <div class="control-hint">MTA wait assessment (60%) + inverse major incidents (40%)</div>
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="slider-street">Street Quietness</label>
          <span class="control-val" id="val-street">{w_s_pct}%</span>
        </div>
        <input id="slider-street" type="range" min="0" max="100" step="1" value="{w_s_pct}">
        <div class="control-hint">Inverse NYC 311 noise, heat/hot-water &amp; construction / 1k</div>
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="slider-bike">Bike Access</label>
          <span class="control-val" id="val-bike">{w_b_pct}%</span>
        </div>
        <input id="slider-bike" type="range" min="0" max="100" step="1" value="{w_b_pct}">
        <div class="control-hint">Citi Bike balanced-dock uptime (65%) + stations/km² (35%)</div>
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="slider-commute">Commute Speed</label>
          <span class="control-val" id="val-commute">{w_c_pct}%</span>
        </div>
        <input id="slider-commute" type="range" min="0" max="100" step="1" value="{w_c_pct}">
        <div class="control-hint">Inverse effective commute (raw minutes + {int(round(result.transfer_penalty_min))}m/transfer) to active hub</div>
      </div>

      <hr class="divider">

      <div class="control-group">
        <div class="control-head">
          <label for="slider-max-rent">Max Median 1BR Rent</label>
          <span class="control-val" id="val-max-rent">{rent_label}</span>
        </div>
        <input id="slider-max-rent" type="range" min="{slider_rent_min}" max="{slider_rent_max}" step="{rent_step}" value="{initial_max_rent}">
        <div class="control-hint">Filter cohort ceiling to find best value inside your budget</div>
      </div>

      <div class="control-group">
        <div class="control-head">
          <label for="slider-max-commute">Max Effective Commute</label>
          <span class="control-val" id="val-max-commute">{initial_max_commute}m eff.</span>
        </div>
        <input id="slider-max-commute" type="range" min="{slider_commute_min}" max="{slider_commute_max}" step="{commute_step}" value="{initial_max_commute}">
        <div class="control-hint">Caps transit minutes + {int(round(result.transfer_penalty_min))}m per transfer to selected hub</div>
      </div>

      <div class="control-group">
        <div class="control-head"><span>Boroughs</span></div>
        <div class="borough-row" id="borough-filters" role="group" aria-label="Filter by borough">
          <button type="button" class="chip-btn active" data-borough="ALL">All</button>
          <button type="button" class="chip-btn" data-borough="Manhattan">Manhattan</button>
          <button type="button" class="chip-btn" data-borough="Brooklyn">Brooklyn</button>
          <button type="button" class="chip-btn" data-borough="Queens">Queens</button>
          <button type="button" class="chip-btn" data-borough="Bronx">Bronx</button>
        </div>
      </div>

      <hr class="divider">

      <div class="control-group" style="margin-bottom:0;">
        <div class="control-head"><span>Quick Presets</span></div>
        <div class="preset-row" id="preset-buttons">
          <button type="button" class="chip-btn" data-preset="balanced">Balanced</button>
          <button type="button" class="chip-btn" data-preset="commute">Fast Commute</button>
          <button type="button" class="chip-btn" data-preset="subway">Subway First</button>
          <button type="button" class="chip-btn" data-preset="quiet">Quiet Streets</button>
          <button type="button" class="chip-btn" data-preset="bike">Bike Rider</button>
          <button type="button" class="chip-btn" data-preset="budget">Under $3,000</button>
        </div>
      </div>
    </aside>

    <div class="panel">
      <div class="chart-header">
        <div>
          <h2>Median 1BR Asking Rent vs Composite Livability Score</h2>
          <p class="panel-sub" id="ols-caption">
            OLS fair-value line: ŷ = {_fmt_currency(result.regression.intercept)} + {result.regression.slope:.1f} × score (R² = {result.regression.r_squared:.2f}). Points below the line trade at a discount to livability.
          </p>
        </div>
      </div>
      <div class="legend-bar">
        {borough_legend_html}
        <span class="legend-item"><span class="legend-line"></span>OLS fair-value line</span>
        <span class="legend-item"><span class="legend-pareto"></span>Pareto frontier (Best Value)</span>
      </div>
      <div class="svg-shell" id="svg-shell">
        {svg_html}
        <div id="scatter-tooltip" class="tooltip" role="status" aria-live="polite"></div>
      </div>
      <div id="selected-detail" class="selected-detail">
        <span><strong>Tip:</strong> Hover any dot for full metrics, or click a dot or table row to inspect its commute transfers, 311 complaint mix, and subway lines.</span>
      </div>
    </div>
  </section>

  <section aria-label="Sortable neighborhood scorecard">
    <div class="section-head">
      <h2>Neighborhood Scorecard</h2>
      <div class="table-actions">
        <span class="meta-pill" id="table-status">Click any column header to sort · Showing {len(result.scored)} neighborhoods</span>
        <button type="button" id="download-csv" class="action-btn">Download Filtered CSV</button>
      </div>
    </div>
    <div class="table-wrap">
      <table class="scorecard" id="scorecard-table">
        <thead>
          <tr>
            <th class="num sortable sort-asc" data-sort="rank" tabindex="0">#</th>
            <th class="sortable" data-sort="name" tabindex="0">Neighborhood</th>
            <th class="sortable" data-sort="borough" tabindex="0">Borough</th>
            <th class="num sortable" data-sort="transit_score" tabindex="0">Transit</th>
            <th class="num sortable" data-sort="street_score" tabindex="0">Quietness</th>
            <th class="num sortable" data-sort="bike_score" tabindex="0">Bike</th>
            <th class="num sortable" data-sort="commute_score" tabindex="0">Commute</th>
            <th class="num sortable" data-sort="composite_score" tabindex="0">Composite</th>
            <th class="num sortable" data-sort="median_asking_rent_usd" tabindex="0">1BR Rent</th>
            <th class="num sortable" data-sort="rent_residual_usd" tabindex="0">Fair-Value Residual</th>
            <th class="num sortable" data-sort="effective_commute_min" tabindex="0">Eff. Commute</th>
            <th class="center sortable" data-sort="is_pareto" tabindex="0">Frontier</th>
          </tr>
        </thead>
        <tbody id="scorecard-body">
          {table_rows_html}
        </tbody>
      </table>
    </div>
  </section>

{bike_section}
  <section aria-label="Methodology and provenance">
    <div class="section-head">
      <h2>Methodology &amp; Data-Source Provenance</h2>
      <span class="prov-badge"><span class="prov-dot"></span>{_esc(result.provenance_badge)}</span>
    </div>
    <div class="method-grid">
      <div class="panel">
        <h2>1. Normalization &amp; Composite Score</h2>
        <p class="panel-sub">Every sub-score scales 0–100 across the full 24-neighborhood benchmark cohort per active work hub so filter changes never distort standalone sub-scores.</p>
        <div class="formula-box">
          transit = 0.60·scale(wait_pct) + 0.40·inv(incidents_10k)<br>
          street  = inv(311_complaints_per_1k)<br>
          bike    = 0.65·scale(dock_avail_pct) + 0.35·scale(stations_km2)<br>
          commute = inv(minutes + {int(round(result.transfer_penalty_min))}·transfers)  [per active work hub]<br>
          score   = (w_t·transit + w_s·street + w_b·bike + w_c·commute) / (w_t + w_s + w_b + w_c)
        </div>
      </div>
      <div class="panel">
        <h2>2. Fair-Value OLS &amp; Pareto Frontier</h2>
        <p class="panel-sub">Ordinary least squares regresses median 1BR rent on composite score across the active filtered neighborhoods.</p>
        <div class="formula-box">
          expected_rent = α + β · composite_score<br>
          residual_usd  = actual_rent − expected_rent<br>
          Pareto: no peer j has rent_j ≤ rent_i and score_j ≥ score_i (strict in ≥1)
        </div>
        <p class="panel-sub" style="margin-bottom:0;">Negative residuals indicate monthly savings relative to the livability trend; Pareto neighborhoods are strictly non-dominated on (rent, composite score).</p>
      </div>
    </div>

    <div class="panel" style="margin-top:16px;">
      <h2>Public Data Sources &amp; Live Fetchers</h2>
      <p class="panel-sub">
        This v0.2 page renders from <code>data/fixtures/nyc_neighborhoods_benchmark.json</code> ({_esc(result.provenance_badge)}). To pull dated live public snapshots directly from Socrata and Citi Bike GBFS without API keys, run <code>python -m nyc_atlas.fetch --out-dir data/snapshots</code> (or <code>--dry-run</code> to inspect queries).
      </p>
      <div style="overflow-x:auto;">
        <table class="sources-table">
          <thead>
            <tr>
              <th>Dataset</th>
              <th>Portal</th>
              <th>Resource ID</th>
              <th>Target Metric</th>
              <th>Link</th>
            </tr>
          </thead>
          <tbody>
            {sources_rows_html}
          </tbody>
        </table>
      </div>
      <ul class="caveat-list">
        <li><strong>Fixture vs live distinction:</strong> Current charts reflect a curated v0.2 benchmark fixture calibrated to public NYC schemas rather than an automated nightly scrape.</li>
        <li><strong>Work-hub transfer penalty:</strong> Effective commute adds a heuristic +{int(round(result.transfer_penalty_min))} minutes per required subway transfer across four NYC job hubs (Midtown / Grand Central, Hudson Yards / Penn, FiDi / Fulton St, Downtown Brooklyn).</li>
        <li><strong>Asking rent ≠ effective renewal rent:</strong> Median 1BR asking rents reflect newly listed market-rate inventory and omit rent-stabilized renewals.</li>
        <li><strong>311 reporting propensity:</strong> Complaint density combines physical street/building nuisance with neighborhood reporting propensity.</li>
        <li><strong>Outer-borough Citi Bike coverage:</strong> Neighborhoods outside Citi Bike's core expansion grid (e.g., Riverdale, Pelham Bay, Bay Ridge) score near zero on bike access by design; lower the Bike Access slider if bike share is irrelevant to your commute.</li>
        <li><strong>Unmeasured amenities:</strong> Fair-value OLS residuals capture rent deviations relative to transit, 311 quietness, bike access, and hub commute speed — not waterfront views, school zoning, or park proximity.</li>
      </ul>
    </div>
  </section>

  <footer>
    <span>NYC Commute &amp; Value Atlas · Pure Python 3.12 + static HTML/SVG · Zero external CDN dependencies</span>
    <span><a href="https://github.com/SamuelJWebber/nyc-commute-value-atlas" target="_blank" rel="noopener noreferrer">SamuelJWebber/nyc-commute-value-atlas</a></span>
  </footer>
</div>

<script id="atlas-data" type="application/json">{_safe_json_for_script(embedded_payload)}</script>
<script>
(() => {{
  const DATA = JSON.parse(document.getElementById("atlas-data").textContent);
  const C = DATA.constants;
  const BOUNDS = DATA.bounds;
  const COLORS = DATA.borough_colors;
  const HUB_LABELS = {{}};
  (DATA.work_hubs || []).forEach((h) => {{
    HUB_LABELS[h.id] = h.label;
  }});

  const state = {{
    wTransit: DATA.defaults.transit,
    wStreet: DATA.defaults.street,
    wBike: DATA.defaults.bike,
    wCommute: DATA.defaults.commute,
    hub: DATA.defaults.hub,
    maxRent: DATA.defaults.max_rent,
    maxCommute: DATA.defaults.max_commute,
    boroughs: new Set(["ALL"]),
    sortKey: "rank",
    sortDir: "asc",
    selectedId: null,
  }};

  const el = (id) => document.getElementById(id);
  const selHub = el("select-hub");
  const sTransit = el("slider-transit");
  const sStreet = el("slider-street");
  const sBike = el("slider-bike");
  const sCommute = el("slider-commute");
  const sMaxRent = el("slider-max-rent");
  const sMaxCommute = el("slider-max-commute");
  const tooltip = el("scatter-tooltip");
  const svgShell = el("svg-shell");

  function escHtml(val) {{
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function fmtCur(v) {{
    return "$" + Math.round(v).toLocaleString("en-US");
  }}

  function fmtSignedCur(v) {{
    const r = Math.round(v);
    if (r < 0) return "-$" + Math.abs(r).toLocaleString("en-US");
    if (r > 0) return "+$" + r.toLocaleString("en-US");
    return "$0";
  }}

  function scale(val, lo, hi, invert) {{
    if (hi <= lo) return 50.0;
    let ratio = Math.max(0, Math.min(1, (val - lo) / (hi - lo)));
    if (invert) ratio = 1 - ratio;
    return ratio * 100.0;
  }}

  function commuteFor(rec, hub) {{
    if (rec.hub_commutes && Object.prototype.hasOwnProperty.call(rec.hub_commutes, hub)) {{
      return rec.hub_commutes[hub];
    }}
    return {{ minutes: rec.midtown_commute_min, transfers: 0 }};
  }}

  function effectiveCommuteMin(rec, hub, transferPenalty) {{
    const hc = commuteFor(rec, hub);
    return Number(hc.minutes) + Number(transferPenalty) * Number(hc.transfers || 0);
  }}

  function fitOls(xs, ys) {{
    const n = xs.length;
    if (n === 0) return {{ intercept: 0, slope: 0, r_squared: 0, rmse: 0, n: 0 }};
    const xm = xs.reduce((a, b) => a + b, 0) / n;
    const ym = ys.reduce((a, b) => a + b, 0) / n;
    let sxx = 0, syy = 0, sxy = 0;
    for (let i = 0; i < n; i++) {{
      const dx = xs[i] - xm;
      const dy = ys[i] - ym;
      sxx += dx * dx;
      syy += dy * dy;
      sxy += dx * dy;
    }}
    if (n < 2 || sxx <= 1e-12) {{
      return {{ intercept: ym, slope: 0, r_squared: 0, rmse: Math.sqrt(syy / n), n }};
    }}
    const slope = sxy / sxx;
    const intercept = ym - slope * xm;
    let sse = 0;
    for (let i = 0; i < n; i++) {{
      const err = ys[i] - (intercept + slope * xs[i]);
      sse += err * err;
    }}
    const r2 = syy <= 1e-12 ? (sse <= 1e-12 ? 1 : 0) : Math.max(0, Math.min(1, 1 - sse / syy));
    return {{ intercept, slope, r_squared: r2, rmse: Math.sqrt(sse / n), n }};
  }}

  function paretoFlags(rents, scores) {{
    const n = rents.length;
    const eps = 1e-9;
    const flags = new Array(n).fill(true);
    for (let i = 0; i < n; i++) {{
      for (let j = 0; j < n; j++) {{
        if (i === j) continue;
        if (
          rents[j] <= rents[i] + eps &&
          scores[j] >= scores[i] - eps &&
          (rents[j] < rents[i] - eps || scores[j] > scores[i] + eps)
        ) {{
          flags[i] = false;
          break;
        }}
      }}
    }}
    return flags;
  }}

  function clipOls(intercept, slope, xMin, xMax, yMin, yMax) {{
    const pts = [];
    const eps = 1e-9;
    for (const x of [xMin, xMax]) {{
      const y = intercept + slope * x;
      if (y >= yMin - eps && y <= yMax + eps) {{
        pts.push([x, Math.max(yMin, Math.min(yMax, y))]);
      }}
    }}
    if (Math.abs(slope) > eps) {{
      for (const y of [yMin, yMax]) {{
        const x = (y - intercept) / slope;
        if (x >= xMin - eps && x <= xMax + eps) {{
          pts.push([Math.max(xMin, Math.min(xMax, x)), y]);
        }}
      }}
    }}
    const uniq = [];
    for (const p of pts) {{
      if (!uniq.some((u) => Math.abs(u[0] - p[0]) < 1e-6 && Math.abs(u[1] - p[1]) < 1e-6)) {{
        uniq.push(p);
      }}
    }}
    if (uniq.length < 2) return null;
    uniq.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    return [uniq[0][0], uniq[0][1], uniq[uniq.length - 1][0], uniq[uniq.length - 1][1]];
  }}

  function computeAtlas(records, bounds, constants, options) {{
    const opts = options || {{}};
    const wTransit = opts.wTransit ?? 30;
    const wStreet = opts.wStreet ?? 25;
    const wBike = opts.wBike ?? 20;
    const wCommute = opts.wCommute ?? 25;
    const hub = opts.hub || "midtown_grand_central";
    const maxRent = opts.maxRent ?? null;
    const maxCommute = opts.maxCommute ?? null;
    const boroughs = opts.boroughs instanceof Set
      ? opts.boroughs
      : new Set(Array.isArray(opts.boroughs) ? opts.boroughs : ["ALL"]);
    const transferPenalty = opts.transferPenalty ?? constants.transfer_penalty_min ?? 5;

    const sumW = wTransit + wStreet + wBike + wCommute;
    const zeroWarn = sumW <= 0;
    const wt = zeroWarn ? 0.25 : wTransit / sumW;
    const ws = zeroWarn ? 0.25 : wStreet / sumW;
    const wb = zeroWarn ? 0.25 : wBike / sumW;
    const wc = zeroWarn ? 0.25 : wCommute / sumW;

    const cBounds = (bounds.hub_commute_bounds && bounds.hub_commute_bounds[hub]) || [0, 0];
    const filtered = records.filter((r) => {{
      if (maxRent !== null && r.median_asking_rent_usd > maxRent) return false;
      const eff = effectiveCommuteMin(r, hub, transferPenalty);
      if (maxCommute !== null && eff > maxCommute) return false;
      if (!boroughs.has("ALL") && !boroughs.has(r.borough)) return false;
      return true;
    }});

    const pre = filtered.map((r) => {{
      const waitN = scale(r.mta_wait_assessment_pct, bounds.wait_min, bounds.wait_max, false);
      const incN = scale(r.mta_incidents_per_10k, bounds.incidents_min, bounds.incidents_max, true);
      const transit_score = constants.transit_wait_weight * waitN + constants.transit_incidents_weight * incN;
      const street_score = scale(r.nyc311_per_1k_pop, bounds.complaints_min, bounds.complaints_max, true);
      const availN = scale(r.citibike_dock_avail_pct, bounds.bike_avail_min, bounds.bike_avail_max, false);
      const densN = scale(r.citibike_stations_per_sqkm, bounds.bike_density_min, bounds.bike_density_max, false);
      const bike_score = constants.bike_dock_avail_weight * availN + constants.bike_density_weight * densN;
      const hc = commuteFor(r, hub);
      const commute_minutes = Number(hc.minutes);
      const commute_transfers = Number(hc.transfers || 0);
      const effective_commute_min = commute_minutes + Number(transferPenalty) * commute_transfers;
      const commute_score = scale(effective_commute_min, cBounds[0], cBounds[1], true);
      const rent_index = scale(r.median_asking_rent_usd, bounds.rent_min, bounds.rent_max, false);
      const composite_score = wt * transit_score + ws * street_score + wb * bike_score + wc * commute_score;
      return {{
        record: r,
        transit_score,
        street_score,
        bike_score,
        commute_score,
        commute_hub: hub,
        commute_minutes,
        commute_transfers,
        effective_commute_min,
        rent_index,
        composite_score,
      }};
    }});

    const xs = pre.map((p) => p.composite_score);
    const ys = pre.map((p) => p.record.median_asking_rent_usd);
    const reg = fitOls(xs, ys);
    const pFlags = paretoFlags(ys, xs);

    const items = pre.map((p, i) => {{
      const expected_rent_usd = reg.intercept + reg.slope * p.composite_score;
      const rent_residual_usd = p.record.median_asking_rent_usd - expected_rent_usd;
      const value_surplus_usd = -rent_residual_usd;
      const value_surplus_pct = expected_rent_usd > 0 ? (value_surplus_usd / expected_rent_usd) * 100 : 0;
      const points_per_1k_rent = p.record.median_asking_rent_usd > 0
        ? p.composite_score / (p.record.median_asking_rent_usd / 1000.0)
        : 0;
      return {{
        ...p,
        expected_rent_usd,
        rent_residual_usd,
        value_surplus_usd,
        value_surplus_pct,
        points_per_1k_rent,
        is_pareto: pFlags[i],
        rank: 0,
        value_rank: 0,
      }};
    }});

    const round9 = (v) => Math.round(v * 1e9);
    const strCmp = (a, b) => (a < b ? -1 : (a > b ? 1 : 0));

    const compOrder = [...items].sort(
      (a, b) =>
        (round9(b.composite_score) - round9(a.composite_score)) ||
        (a.record.median_asking_rent_usd - b.record.median_asking_rent_usd) ||
        strCmp(a.record.name, b.record.name)
    );
    compOrder.forEach((item, idx) => {{ item.rank = idx + 1; }});

    const valOrder = [...items].sort(
      (a, b) =>
        (round9(b.value_surplus_usd) - round9(a.value_surplus_usd)) ||
        (round9(b.composite_score) - round9(a.composite_score)) ||
        strCmp(a.record.name, b.record.name)
    );
    valOrder.forEach((item, idx) => {{ item.value_rank = idx + 1; }});

    return {{ items: compOrder, reg, weights: [wt, ws, wb, wc], zeroWarn }};
  }}

  function computeCohort() {{
    const out = computeAtlas(DATA.records, BOUNDS, C, {{
      wTransit: state.wTransit,
      wStreet: state.wStreet,
      wBike: state.wBike,
      wCommute: state.wCommute,
      hub: state.hub,
      maxRent: state.maxRent,
      maxCommute: state.maxCommute,
      boroughs: state.boroughs,
      transferPenalty: C.transfer_penalty_min,
    }});
    el("weight-warn").style.display = out.zeroWarn ? "block" : "none";
    return out;
  }}

  function renderSvg(items, reg) {{
    const width = 820, height = 460;
    const padL = 74, padR = 34, padT = 34, padB = 56;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const svg = el("scatter-svg");

    if (!items.length) {{
      svg.innerHTML =
        '<text x="410" y="230" text-anchor="middle" class="empty-msg">' +
        "No neighborhoods match the active rent, commute, and borough filters.</text>";
      return;
    }}

    const xs = items.map((s) => s.composite_score);
    const ys = items.map((s) => s.record.median_asking_rent_usd);
    let xLo = Math.max(0, Math.floor((Math.min(...xs) - 6) / 10) * 10);
    let xHi = Math.min(100, Math.ceil((Math.max(...xs) + 6) / 10) * 10);
    if (xHi - xLo < 20) {{ xLo = 0; xHi = 100; }}
    let yLo = Math.max(0, Math.floor((Math.min(...ys) - 250) / 500) * 500);
    let yHi = Math.ceil((Math.max(...ys) + 300) / 500) * 500;
    if (yHi - yLo < 1000) yHi = yLo + 1000;

    const sx = (v) => padL + ((v - xLo) / (xHi - xLo)) * plotW;
    const sy = (v) => padT + plotH - ((v - yLo) / (yHi - yLo)) * plotH;

    const parts = [];
    parts.push(`<rect x="${{padL}}" y="${{padT}}" width="${{plotW}}" height="${{plotH}}" rx="6" class="plot-bg" />`);

    for (let yt = yLo; yt <= yHi + 1e-6; yt += 500) {{
      const py = sy(yt).toFixed(1);
      parts.push(`<line x1="${{padL}}" y1="${{py}}" x2="${{padL + plotW}}" y2="${{py}}" class="grid-line" />`);
      parts.push(`<text x="${{padL - 10}}" y="${{(sy(yt) + 4).toFixed(1)}}" text-anchor="end" class="axis-tick">${{fmtCur(yt)}}</text>`);
    }}
    for (let xt = xLo; xt <= xHi + 1e-6; xt += 10) {{
      const px = sx(xt).toFixed(1);
      parts.push(`<line x1="${{px}}" y1="${{padT}}" x2="${{px}}" y2="${{padT + plotH}}" class="grid-line" />`);
      parts.push(`<text x="${{px}}" y="${{padT + plotH + 20}}" text-anchor="middle" class="axis-tick">${{Math.round(xt)}}</text>`);
    }}

    parts.push(`<text x="${{padL + 12}}" y="${{padT + 20}}" class="zone-label zone-premium">ABOVE FAIR VALUE · RENT PREMIUM</text>`);
    parts.push(`<text x="${{padL + plotW - 12}}" y="${{padT + plotH - 12}}" text-anchor="end" class="zone-label zone-value">BELOW FAIR VALUE · UNDERVALUED</text>`);

    if (reg.n >= 2) {{
      const seg = clipOls(reg.intercept, reg.slope, xLo, xHi, yLo, yHi);
      if (seg) {{
        parts.push(
          `<line class="ols-line" x1="${{sx(seg[0]).toFixed(1)}}" y1="${{sy(seg[1]).toFixed(1)}}" x2="${{sx(seg[2]).toFixed(1)}}" y2="${{sy(seg[3]).toFixed(1)}}" />`
        );
      }}
    }}

    const paretoPts = items
      .filter((s) => s.is_pareto)
      .sort((a, b) => a.record.median_asking_rent_usd - b.record.median_asking_rent_usd || a.composite_score - b.composite_score);

    if (paretoPts.length >= 2) {{
      const coords = paretoPts
        .map((s) => `${{sx(s.composite_score).toFixed(1)}},${{sy(s.record.median_asking_rent_usd).toFixed(1)}}`)
        .join(" ");
      parts.push(`<polyline class="pareto-line" points="${{coords}}" />`);
    }}

    for (const s of paretoPts) {{
      const px = sx(s.composite_score).toFixed(1);
      const pyA = sy(s.record.median_asking_rent_usd).toFixed(1);
      const pyE = sy(Math.max(yLo, Math.min(yHi, s.expected_rent_usd))).toFixed(1);
      parts.push(`<line class="residual-guide" x1="${{px}}" y1="${{pyA}}" x2="${{px}}" y2="${{pyE}}" />`);
    }}

    for (const s of items) {{
      const px = sx(s.composite_score);
      const py = sy(s.record.median_asking_rent_usd);
      const color = COLORS[s.record.borough] || "#445566";
      const r = s.is_pareto ? 7.2 : 5.6;
      const sel = state.selectedId === s.record.id ? " selected" : "";
      const pCls = s.is_pareto ? " is-pareto" : "";
      parts.push(
        `<g class="point-node${{pCls}}${{sel}}" data-id="${{escHtml(s.record.id)}}" tabindex="0" role="button" aria-label="${{escHtml(s.record.name)}} (${{escHtml(s.record.borough)}}): score ${{s.composite_score.toFixed(1)}}, rent ${{fmtCur(s.record.median_asking_rent_usd)}}">`
      );
      if (s.is_pareto) {{
        parts.push(`<circle cx="${{px.toFixed(1)}}" cy="${{py.toFixed(1)}}" r="${{(r + 4.2).toFixed(1)}}" class="pareto-ring" />`);
      }}
      parts.push(`<circle cx="${{px.toFixed(1)}}" cy="${{py.toFixed(1)}}" r="${{r.toFixed(1)}}" fill="${{color}}" class="point-dot" />`);
      if (s.is_pareto || s.rank <= 3 || s.value_rank <= 3 || state.selectedId === s.record.id) {{
        const anchor = px > padL + plotW - 115 ? "end" : "start";
        const dx = anchor === "end" ? -11 : 11;
        const dy = py > padT + 36 ? -9 : 14;
        parts.push(
          `<text x="${{(px + dx).toFixed(1)}}" y="${{(py + dy).toFixed(1)}}" text-anchor="${{anchor}}" class="point-label${{s.is_pareto ? " pareto-label" : ""}}">${{escHtml(s.record.name)}}</text>`
        );
      }}
      parts.push("</g>");
    }}

    parts.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{height - 12}}" text-anchor="middle" class="axis-title">Composite Livability Score (0–100 · higher is better)</text>`);
    parts.push(`<text x="20" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 20 ${{(padT + plotH / 2).toFixed(1)}})" class="axis-title">Median 1BR Asking Rent ($/mo)</text>`);

    svg.innerHTML = parts.join("");

    const byId = new Map(items.map((it) => [it.record.id, it]));
    svg.querySelectorAll(".point-node").forEach((node) => {{
      const id = node.getAttribute("data-id");
      const item = byId.get(id);
      if (!item) return;
      node.addEventListener("mouseenter", (ev) => showTooltip(item, ev));
      node.addEventListener("mousemove", (ev) => positionTooltip(ev));
      node.addEventListener("mouseleave", hideTooltip);
      node.addEventListener("focus", () => showTooltipCentered(item, node));
      node.addEventListener("blur", hideTooltip);
      node.addEventListener("click", () => selectNeighborhood(id));
      node.addEventListener("keydown", (ev) => {{
        if (ev.key === "Enter" || ev.key === " ") {{
          ev.preventDefault();
          selectNeighborhood(id);
        }}
      }});
    }});
  }}

  function tooltipHtml(item) {{
    const r = item.record;
    const hubLabel = HUB_LABELS[item.commute_hub] || item.commute_hub;
    const resStr = fmtSignedCur(item.rent_residual_usd) + "/mo";
    return (
      `<div class="tt-title">${{escHtml(r.name)}} ${{item.is_pareto ? "· Best Value" : ""}}</div>` +
      `<div class="tt-sub">${{escHtml(r.borough)}} · Lines: ${{escHtml(r.subway_lines.join(", "))}} · ${{Math.round(item.effective_commute_min)}}m eff. (${{item.commute_minutes}}m, ${{item.commute_transfers}} xfer) to ${{escHtml(hubLabel)}}</div>` +
      `<div class="tt-grid">` +
      `<span>Composite score</span><strong>${{item.composite_score.toFixed(1)}} (#${{item.rank}})</strong>` +
      `<span>Transit / Quiet / Bike / Commute</span><span>${{item.transit_score.toFixed(0)}} / ${{item.street_score.toFixed(0)}} / ${{item.bike_score.toFixed(0)}} / ${{item.commute_score.toFixed(0)}}</span>` +
      `<span>Actual 1BR rent</span><strong>${{fmtCur(r.median_asking_rent_usd)}}</strong>` +
      `<span>OLS fair-value rent</span><span>${{fmtCur(item.expected_rent_usd)}}</span>` +
      `<span>Fair-value residual</span><strong>${{resStr}} (${{(-item.value_surplus_pct).toFixed(1)}}%)</strong>` +
      `</div>` +
      `<div class="tt-note">${{escHtml(r.notes)}}</div>`
    );
  }}

  function showTooltip(item, ev) {{
    tooltip.innerHTML = tooltipHtml(item);
    tooltip.classList.add("visible");
    positionTooltip(ev);
  }}

  function positionTooltip(ev) {{
    const rect = svgShell.getBoundingClientRect();
    let left = ev.clientX - rect.left + 14;
    let top = ev.clientY - rect.top - 12;
    const ttW = tooltip.offsetWidth || 250;
    const ttH = tooltip.offsetHeight || 160;
    if (left + ttW > rect.width - 8) left = ev.clientX - rect.left - ttW - 14;
    if (top + ttH > rect.height - 8) top = rect.height - ttH - 8;
    if (top < 6) top = 6;
    if (left < 6) left = 6;
    tooltip.style.left = left + "px";
    tooltip.style.top = top + "px";
  }}

  function showTooltipCentered(item, node) {{
    const shellRect = svgShell.getBoundingClientRect();
    const nodeRect = node.getBoundingClientRect();
    tooltip.innerHTML = tooltipHtml(item);
    tooltip.classList.add("visible");
    const left = Math.max(8, Math.min(shellRect.width - 270, nodeRect.left - shellRect.left + 16));
    const top = Math.max(8, nodeRect.top - shellRect.top - 10);
    tooltip.style.left = left + "px";
    tooltip.style.top = top + "px";
  }}

  function hideTooltip() {{
    tooltip.classList.remove("visible");
  }}

  function sortItems(items) {{
    const key = state.sortKey;
    const mult = state.sortDir === "asc" ? 1 : -1;
    const strCmp = (a, b) => (a < b ? -1 : (a > b ? 1 : 0));
    return [...items].sort((a, b) => {{
      const va = key in a ? a[key] : a.record[key];
      const vb = key in b ? b[key] : b.record[key];
      if (typeof va === "boolean") return (Number(va) - Number(vb)) * mult || (a.rank - b.rank);
      if (typeof va === "string") return strCmp(va, vb) * mult;
      return (va - vb) * mult || strCmp(a.record.name, b.record.name);
    }});
  }}

  function renderTable(items) {{
    const sorted = sortItems(items);
    const tbody = el("scorecard-body");
    el("table-status").textContent =
      `Click any column header to sort · Showing ${{sorted.length}} neighborhood${{sorted.length === 1 ? "" : "s"}}`;

    if (!sorted.length) {{
      tbody.innerHTML = '<tr><td colspan="12" style="text-align:center;color:var(--muted);padding:24px;">No neighborhoods match the active rent, commute, and borough filters.</td></tr>';
      return;
    }}

    tbody.innerHTML = sorted.map((s) => {{
      const r = s.record;
      const bColor = COLORS[r.borough] || "#445566";
      const lines = r.subway_lines.slice(0, 5).map((ln) => `<span class="line-pill">${{escHtml(ln)}}</span>`).join("") +
        (r.subway_lines.length > 5 ? `<span class="line-pill line-more">+${{r.subway_lines.length - 5}}</span>` : "");
      const resCls = s.rent_residual_usd <= -50 ? "res-good" : (s.rent_residual_usd >= 50 ? "res-bad" : "res-flat");
      const pareto = s.is_pareto ? '<span class="pareto-badge">Best Value</span>' : '<span class="muted-dash">—</span>';
      const rowCls = [s.is_pareto ? "pareto-row" : "", state.selectedId === r.id ? "selected-row" : ""].filter(Boolean).join(" ");
      const commuteSub = s.commute_transfers === 0
        ? `${{s.commute_minutes}}m · direct`
        : `${{s.commute_minutes}}m + ${{s.commute_transfers}} xfer`;
      const commuteTitle = `${{s.commute_minutes}}m raw + ${{s.commute_transfers}} transfer(s) (${{Math.round(s.effective_commute_min)}}m effective)`;
      return (
        `<tr data-id="${{escHtml(r.id)}}" class="${{rowCls}}">` +
        `<td class="num rank-cell">${{s.rank}}</td>` +
        `<td class="name-cell"><div class="nb-name">${{escHtml(r.name)}}</div><div class="line-row">${{lines}}</div></td>` +
        `<td><span class="borough-tag"><span class="b-dot" style="background:${{bColor}}"></span>${{escHtml(r.borough)}}</span></td>` +
        `<td class="num" title="Wait assessment ${{r.mta_wait_assessment_pct.toFixed(1)}}% · ${{r.mta_incidents_per_10k.toFixed(1)}} incidents/10k"><div class="bar-cell"><span>${{s.transit_score.toFixed(1)}}</span><span class="mini-bar"><i style="width:${{s.transit_score.toFixed(1)}}%"></i></span></div></td>` +
        `<td class="num" title="${{r.nyc311_per_1k_pop.toFixed(1)}} 311 complaints/1k (noise ${{r.nyc311_noise_per_1k.toFixed(1)}}, heat ${{r.nyc311_heat_per_1k.toFixed(1)}}, constr ${{r.nyc311_construction_per_1k.toFixed(1)}})"><div class="bar-cell"><span>${{s.street_score.toFixed(1)}}</span><span class="mini-bar"><i style="width:${{s.street_score.toFixed(1)}}%"></i></span></div></td>` +
        `<td class="num" title="Dock uptime ${{r.citibike_dock_avail_pct.toFixed(1)}}% · ${{r.citibike_stations_per_sqkm.toFixed(1)}} stations/km2"><div class="bar-cell"><span>${{s.bike_score.toFixed(1)}}</span><span class="mini-bar"><i style="width:${{s.bike_score.toFixed(1)}}%"></i></span></div></td>` +
        `<td class="num" title="${{escHtml(commuteTitle)}}"><div class="bar-cell"><span>${{s.commute_score.toFixed(1)}}</span><span class="mini-bar"><i style="width:${{s.commute_score.toFixed(1)}}%"></i></span></div></td>` +
        `<td class="num comp-cell">${{s.composite_score.toFixed(1)}}</td>` +
        `<td class="num rent-cell">${{fmtCur(r.median_asking_rent_usd)}}</td>` +
        `<td class="num"><span class="res-pill ${{resCls}}">${{fmtSignedCur(s.rent_residual_usd)}}</span><span class="res-sub">(${{(-s.value_surplus_pct).toFixed(1)}}%)</span></td>` +
        `<td class="num" title="${{escHtml(commuteTitle)}}"><strong>${{Math.round(s.effective_commute_min)}}m</strong><span class="res-sub">${{commuteSub}}</span></td>` +
        `<td class="center">${{pareto}}</td>` +
        `</tr>`
      );
    }}).join("");

    tbody.querySelectorAll("tr[data-id]").forEach((tr) => {{
      tr.addEventListener("click", () => selectNeighborhood(tr.getAttribute("data-id")));
    }});
  }}

  function renderSelectedDetail(items) {{
    const box = el("selected-detail");
    const found = items.find((s) => s.record.id === state.selectedId);
    if (!found) {{
      box.innerHTML = "<span><strong>Tip:</strong> Hover any dot for full metrics, or click a dot or table row to inspect its commute transfers, 311 complaint mix, and subway lines.</span>";
      return;
    }}
    const r = found.record;
    const hubLabel = HUB_LABELS[found.commute_hub] || found.commute_hub;
    box.innerHTML =
      `<span><strong>${{escHtml(r.name)}} (${{escHtml(r.borough)}})</strong> · Lines ${{escHtml(r.subway_lines.join(", "))}} · ${{Math.round(found.effective_commute_min)}}m eff. (${{found.commute_minutes}}m + ${{found.commute_transfers}} xfer) to ${{escHtml(hubLabel)}}</span>` +
      `<span>MTA wait ${{r.mta_wait_assessment_pct.toFixed(1)}}% · ${{r.mta_incidents_per_10k.toFixed(1)}} inc/10k · 311: ${{r.nyc311_per_1k_pop.toFixed(0)}}/1k (noise ${{r.nyc311_noise_per_1k.toFixed(0)}}, heat ${{r.nyc311_heat_per_1k.toFixed(0)}}, constr ${{r.nyc311_construction_per_1k.toFixed(0)}}) · Citi Bike ${{r.citibike_dock_avail_pct.toFixed(1)}}% uptime (${{r.citibike_stations_per_sqkm.toFixed(1)}}/km²)</span>` +
      `<span style="color:var(--ink-2);width:100%;">${{escHtml(r.notes)}}</span>`;
  }}

  function updateKpis(items, reg, weights) {{
    const [wt, ws, wb, wc] = weights;
    const pT = Math.round(wt * 100);
    const pS = Math.round(ws * 100);
    const pB = Math.round(wb * 100);
    const pC = Math.round(wc * 100);
    const hubLabel = HUB_LABELS[state.hub] || state.hub;

    el("val-transit").textContent = pT + "%";
    el("val-street").textContent = pS + "%";
    el("val-bike").textContent = pB + "%";
    el("val-commute").textContent = pC + "%";
    el("val-max-rent").textContent = "$" + state.maxRent.toLocaleString("en-US", {{ maximumFractionDigits: 2 }});
    el("val-max-commute").textContent = `${{state.maxCommute}}m eff.`;

    el("kpi-count").textContent = `${{items.length}} / ${{DATA.records.length}}`;
    el("kpi-weights").textContent = `Weights: ${{pT}}% / ${{pS}}% / ${{pB}}% / ${{pC}}% · ${{hubLabel}}`;

    if (!items.length) {{
      el("kpi-med-rent").textContent = "—";
      el("kpi-rent-range").textContent = "No matching neighborhoods";
      el("kpi-slope").textContent = "—";
      el("kpi-r2").textContent = "R² = —";
      el("kpi-pareto-count").textContent = "0 neighborhoods";
      el("kpi-bargain").textContent = "Top bargain: —";
      el("ols-caption").textContent = "Adjust the rent ceiling, commute cap, or borough toggles to display neighborhoods.";
      return;
    }}

    const rents = items.map((s) => s.record.median_asking_rent_usd).sort((a, b) => a - b);
    const mid = Math.floor(rents.length / 2);
    const med = rents.length % 2 ? rents[mid] : (rents[mid - 1] + rents[mid]) / 2;
    el("kpi-med-rent").textContent = fmtCur(med);
    el("kpi-rent-range").textContent = `Range ${{fmtCur(rents[0])}} – ${{fmtCur(rents[rents.length - 1])}}`;

    el("kpi-slope").textContent = `${{fmtSignedCur(reg.slope)}}/pt`;
    el("kpi-r2").textContent = `R² = ${{reg.r_squared.toFixed(2)}} · RMSE ${{fmtCur(reg.rmse)}}`;

    const paretoCount = items.filter((s) => s.is_pareto).length;
    el("kpi-pareto-count").textContent = `${{paretoCount}} neighborhood${{paretoCount === 1 ? "" : "s"}}`;
    const best = items.reduce((acc, cur) => (cur.rent_residual_usd < acc.rent_residual_usd ? cur : acc), items[0]);
    el("kpi-bargain").textContent = `Top bargain: ${{best.record.name}} (${{fmtSignedCur(best.rent_residual_usd)}}/mo)`;
    el("ols-caption").textContent =
      `OLS fair-value line: ŷ = ${{fmtCur(reg.intercept)}} + ${{reg.slope.toFixed(1)}} × score (R² = ${{reg.r_squared.toFixed(2)}}). Points below the line trade at a discount to livability.`;
  }}

  function csvEscape(val) {{
    const s = String(val ?? "");
    if (/[",\\r\\n]/.test(s)) {{
      return '"' + s.replace(/"/g, '""') + '"';
    }}
    return s;
  }}

  function buildCsv(items, hub, hubLabel) {{
    const headers = [
      "rank",
      "name",
      "borough",
      "work_hub",
      "work_hub_label",
      "commute_minutes",
      "commute_transfers",
      "effective_commute_min",
      "commute_score",
      "transit_score",
      "street_score",
      "bike_score",
      "composite_score",
      "median_asking_rent_usd",
      "expected_rent_usd",
      "rent_residual_usd",
      "value_surplus_pct",
      "is_pareto",
      "subway_lines",
    ];
    const rows = [headers.join(",")];
    for (const s of items) {{
      const r = s.record;
      rows.push([
        s.rank,
        r.name,
        r.borough,
        hub,
        hubLabel,
        s.commute_minutes,
        s.commute_transfers,
        Math.round(s.effective_commute_min * 100) / 100,
        s.commute_score.toFixed(2),
        s.transit_score.toFixed(2),
        s.street_score.toFixed(2),
        s.bike_score.toFixed(2),
        s.composite_score.toFixed(2),
        Math.round(r.median_asking_rent_usd),
        Math.round(s.expected_rent_usd),
        Math.round(s.rent_residual_usd),
        s.value_surplus_pct.toFixed(2),
        s.is_pareto ? "true" : "false",
        (r.subway_lines || []).join(", "),
      ].map(csvEscape).join(","));
    }}
    return rows.join("\\r\\n") + "\\r\\n";
  }}

  function downloadFilteredCsv() {{
    const {{ items }} = computeCohort();
    const sorted = sortItems(items);
    const hubLabel = HUB_LABELS[state.hub] || state.hub;
    const csv = buildCsv(sorted, state.hub, hubLabel);
    const blob = new Blob([csv], {{ type: "text/csv;charset=utf-8;" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nyc-atlas-${{state.hub}}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }}

  function selectNeighborhood(id) {{
    state.selectedId = state.selectedId === id ? null : id;
    renderAll();
  }}

  function renderAll() {{
    const {{ items, reg, weights }} = computeCohort();
    updateKpis(items, reg, weights);
    renderSvg(items, reg);
    renderTable(items);
    renderSelectedDetail(items);
  }}

  selHub.addEventListener("change", () => {{
    state.hub = selHub.value;
    renderAll();
  }});

  // Slider bindings
  [
    [sTransit, "wTransit"],
    [sStreet, "wStreet"],
    [sBike, "wBike"],
    [sCommute, "wCommute"],
    [sMaxRent, "maxRent"],
    [sMaxCommute, "maxCommute"],
  ].forEach(([input, field]) => {{
    input.addEventListener("input", () => {{
      state[field] = Number(input.value);
      renderAll();
    }});
  }});

  // Borough filter toggles
  el("borough-filters").addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-borough]");
    if (!btn) return;
    const b = btn.getAttribute("data-borough");
    if (b === "ALL") {{
      state.boroughs = new Set(["ALL"]);
    }} else {{
      state.boroughs.delete("ALL");
      if (state.boroughs.has(b)) state.boroughs.delete(b);
      else state.boroughs.add(b);
      if (state.boroughs.size === 0) state.boroughs.add("ALL");
    }}
    el("borough-filters").querySelectorAll("button").forEach((node) => {{
      const val = node.getAttribute("data-borough");
      node.classList.toggle("active", state.boroughs.has(val));
    }});
    renderAll();
  }});

  // Quick presets
  const PRESETS = {{
    balanced: {{ t: 30, s: 25, b: 20, c: 25, maxRent: DATA.defaults.max_rent, maxCommute: DATA.defaults.max_commute }},
    commute: {{ t: 20, s: 15, b: 10, c: 55, maxRent: DATA.defaults.max_rent, maxCommute: DATA.defaults.max_commute }},
    subway: {{ t: 55, s: 15, b: 10, c: 20, maxRent: DATA.defaults.max_rent, maxCommute: DATA.defaults.max_commute }},
    quiet: {{ t: 15, s: 60, b: 10, c: 15, maxRent: DATA.defaults.max_rent, maxCommute: DATA.defaults.max_commute }},
    bike: {{ t: 15, s: 15, b: 55, c: 15, maxRent: DATA.defaults.max_rent, maxCommute: DATA.defaults.max_commute }},
    budget: {{ t: 30, s: 25, b: 20, c: 25, maxRent: Math.min(3000, DATA.defaults.max_rent), maxCommute: DATA.defaults.max_commute }},
  }};
  el("preset-buttons").addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-preset]");
    if (!btn) return;
    const p = PRESETS[btn.getAttribute("data-preset")];
    if (!p) return;
    state.wTransit = p.t;
    state.wStreet = p.s;
    state.wBike = p.b;
    state.wCommute = p.c;
    state.maxRent = p.maxRent;
    state.maxCommute = p.maxCommute;
    sTransit.value = String(p.t);
    sStreet.value = String(p.s);
    sBike.value = String(p.b);
    sCommute.value = String(p.c);
    sMaxRent.value = String(p.maxRent);
    sMaxCommute.value = String(p.maxCommute);
    renderAll();
  }});

  // CSV export button
  el("download-csv").addEventListener("click", downloadFilteredCsv);

  // Table header sorting
  document.querySelectorAll("#scorecard-table th.sortable").forEach((th) => {{
    const trigger = () => {{
      const key = th.getAttribute("data-sort");
      if (state.sortKey === key) {{
        state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      }} else {{
        state.sortKey = key;
        state.sortDir = (
          key === "rank" ||
          key === "name" ||
          key === "borough" ||
          key === "median_asking_rent_usd" ||
          key === "rent_residual_usd" ||
          key === "effective_commute_min" ||
          key === "midtown_commute_min"
        ) ? "asc" : "desc";
      }}
      document.querySelectorAll("#scorecard-table th.sortable").forEach((h) => {{
        h.classList.remove("sort-asc", "sort-desc");
      }});
      th.classList.add(state.sortDir === "asc" ? "sort-asc" : "sort-desc");
      renderAll();
    }};
    th.addEventListener("click", trigger);
    th.addEventListener("keydown", (ev) => {{
      if (ev.key === "Enter" || ev.key === " ") {{
        ev.preventDefault();
        trigger();
      }}
    }});
  }});

  // Light / Dark theme toggle
  el("theme-toggle").addEventListener("click", () => {{
    const root = document.documentElement;
    const current = root.getAttribute("data-theme");
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const next = current ? (current === "dark" ? "light" : "dark") : (prefersDark ? "light" : "dark");
    root.setAttribute("data-theme", next);
  }});

  // Expose deterministic pure engine for parity testing
  globalThis.__NYC_ATLAS_ENGINE__ = {{
    scale,
    fitOls,
    paretoFlags,
    commuteFor,
    effectiveCommuteMin,
    computeAtlas,
    buildCsv,
    DATA,
  }};

  // Wire initial interactive listeners without losing static SSR parity
  renderAll();
}})();
</script>
</body>
</html>
"""


def build_dashboard(
    fixture_path: Path | str = DEFAULT_FIXTURE_PATH,
    output_path: Path | str = DEFAULT_OUTPUT_PATH,
    weights: ScoreWeights | None = None,
    *,
    hub: str = DEFAULT_HUB,
    max_rent_usd: float | None = None,
    max_commute_min: float | None = None,
) -> Path:
    """Score `fixture_path` and write the rendered static dashboard to `output_path`."""
    result = score_atlas(
        fixture_path,
        weights=weights,
        hub=hub,
        max_rent_usd=max_rent_usd,
        max_commute_min=max_commute_min,
    )
    html_text = render_dashboard_html(result, load_bike_october_summary())
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the static interactive NYC Commute & Value Atlas HTML dashboard."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_FIXTURE_PATH,
        help="Path to the benchmark or live snapshot JSON file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Destination HTML path (default: docs/index.html).",
    )
    parser.add_argument("--hub", choices=WORK_HUBS, default=DEFAULT_HUB)
    parser.add_argument("--w-transit", type=float, default=0.30)
    parser.add_argument("--w-street", type=float, default=0.25)
    parser.add_argument("--w-bike", type=float, default=0.20)
    parser.add_argument("--w-commute", type=float, default=0.25)
    parser.add_argument("--max-rent", type=float, default=None)
    parser.add_argument("--max-commute", type=float, default=None)
    args = parser.parse_args(argv)

    weights = ScoreWeights(
        transit=args.w_transit,
        street=args.w_street,
        bike=args.w_bike,
        commute=args.w_commute,
    )
    out = build_dashboard(
        args.input,
        args.output,
        weights=weights,
        hub=args.hub,
        max_rent_usd=args.max_rent,
        max_commute_min=args.max_commute,
    )
    print(f"Generated interactive dashboard: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
