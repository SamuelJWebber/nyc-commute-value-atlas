"""Plain-language bar chart of the cross-event closure synthesis.

Companion to closure_forest_plot.py: this is the user-facing version.
Percents instead of log coefficients, plain event names, no
significance stars, no p-values, no pooled-estimate jargon. Bars show
the estimated percent change in rides near closed stops on closure
weekends vs ordinary weekends at the same stations; the thin line is
the range consistent with the data (95% interval). Associations, not
proof - the figure says so.

Reads results/closure_synthesis_2026-11-26.json (offline) and writes
docs/figures/closure_synthesis_plain.svg.
"""

import json
import math
import os

HERE = os.path.dirname(__file__)
SYNTH = os.path.join(HERE, "..", "..", "results",
                     "closure_synthesis_2026-11-26.json")
OUT = os.path.join(HERE, "..", "..", "docs", "figures",
                   "closure_synthesis_plain.svg")

W = 560
M_L, M_R = 130, 60
X_LO, X_HI = -80.0, 115.0

SEG_COLOR = {"north": "#1f5fa8", "south": "#c85a17",
             "clintonhill": "#777777"}
SEG_NAME = {"north": "North segment", "south": "South segment",
            "clintonhill": "Clinton Hill"}

# Plain labels + chronological order within each segment group.
PLAIN = {
    "north_mayjun2024": "May-Jun 2024",
    "north_jun2025_partial": "Jun 2025 (partial)",
    "north_julaug2025": "Jul-Aug 2025",
    "north_oct2025": "Oct 2025",
    "north_dec2025": "Dec 2025",
    "north_febmar2026": "Feb-Mar 2026",
    "north_apr2026": "Apr 2026",
    "north_jun6_2026": "Jun 6, 2026",
    "north_jun20_2026": "Jun 20, 2026",
    "north_jul2026": "Jul 2026",
    "north_aug2026": "Aug 2026",
    "north_sep12_2026": "Sep 12, 2026",
    "north_sep26_2026": "Sep 26, 2026",
    "south_jan2026": "Jan 2026",
    "south_may2026": "May 2026",
    "clintonhill_febmar2025": "Feb-Mar 2025",
}
GROUP_ORDER = {"north": [
    "north_mayjun2024", "north_jun2025_partial", "north_julaug2025",
    "north_oct2025", "north_dec2025", "north_febmar2026",
    "north_apr2026", "north_jun6_2026", "north_jun20_2026",
    "north_jul2026", "north_aug2026", "north_sep12_2026",
    "north_sep26_2026",
], "south": ["south_jan2026", "south_may2026"],
   "clintonhill": ["clintonhill_febmar2025"]}


def xpix(v):
    return M_L + (v - X_LO) / (X_HI - X_LO) * (W - M_L - M_R)


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pct(est):
    return (math.exp(est) - 1.0) * 100.0


def render(synth):
    by_cohort = {e["cohort"]: e for e in synth["event_table"]}
    rows = []  # (kind, payload)
    for seg in ("north", "south", "clintonhill"):
        ids = GROUP_ORDER[seg]
        rows.append(("header", (seg, len(ids))))
        if seg == "north":
            fe = synth["pools"]["north"]["fixed_effect"]
            rows.append(("avg", fe))
        for cid in ids:
            rows.append(("event", by_cohort[cid]))
        if seg == "south":
            rows.append(("note", "These two point opposite ways, "
                                 "so no south average is shown."))
    row_h, head_h, note_h = 26, 30, 22
    top = 66
    h = top
    for kind, _ in rows:
        h += head_h if kind == "header" else note_h if kind == "note" \
            else row_h
    h += 64  # axis labels + footnote
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" '
                 'height="%d" font-family="Helvetica, Arial, sans-serif">'
                 % (W, h))
    parts.append('<rect width="%d" height="%d" fill="white"/>' % (W, h))
    parts.append('<text x="10" y="24" font-size="16" font-weight="bold">'
                 'Rides near closed G stops on closure weekends</text>')
    parts.append('<text x="10" y="42" font-size="12" fill="#555">'
                 'Change vs ordinary weekends at the same stations, '
                 '16 events, 2024-2026.</text>')
    parts.append('<text x="10" y="57" font-size="12" fill="#555">'
                 'Associations, not proof.</text>')
    # gridlines + axis tick labels
    for v in (-50.0, 0.0, 50.0, 100.0):
        x = xpix(v)
        parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" '
                     'stroke="%s" stroke-width="1"/>' % (
                         x, top - 8, x, h - 56,
                         "#333333" if v == 0 else "#e2e2e2"))
        parts.append('<text x="%.1f" y="%d" font-size="11" fill="#666" '
                     'text-anchor="middle">%s</text>' % (
                         x, h - 42, "0%" if v == 0 else "%+d%%" % v))
    y = top
    for kind, payload in rows:
        if kind == "header":
            seg, n = payload
            y += head_h
            parts.append('<text x="10" y="%.1f" font-size="13" '
                         'font-weight="bold" fill="%s">%s - %d event%s'
                         '</text>' % (y - 8, SEG_COLOR[seg],
                                      SEG_NAME[seg], n,
                                      "" if n == 1 else "s"))
            continue
        if kind == "note":
            y += note_h
            parts.append('<text x="%d" y="%.1f" font-size="11" '
                         'fill="#777" font-style="italic">%s</text>'
                         % (M_L, y - 6, esc(payload)))
            continue
        y += row_h
        cy = y - row_h / 2
        if kind == "avg":
            est = pct(payload["pooled"])
            lo = pct(payload["ci95"][0])
            hi = pct(payload["ci95"][1])
            label = "Average, %d events" % payload["k"]
            color = SEG_COLOR["north"]
            bar_h, bold = 12, True
        else:
            est = payload["approx_pct"]
            lo = pct(payload["ci95"][0])
            hi = pct(payload["ci95"][1])
            label = PLAIN[payload["cohort"]]
            color = SEG_COLOR[payload["segment"]]
            bar_h, bold = 9, False
        parts.append('<text x="%d" y="%.1f" font-size="12" fill="%s"%s '
                     'text-anchor="end">%s</text>' % (
                         M_L - 8, cy + 4, "#333" if not bold else color,
                         ' font-weight="bold"' if bold else "",
                         esc(label)))
        # range line
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                     'stroke="%s" stroke-width="1.5" opacity="0.55"/>' % (
                         xpix(max(lo, X_LO)), cy,
                         xpix(min(hi, X_HI)), cy, color))
        # bar from zero to estimate
        x0, x1 = xpix(0.0), xpix(est)
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%d" '
                     'fill="%s" opacity="0.85"/>' % (
                         min(x0, x1), cy - bar_h / 2, abs(x1 - x0),
                         bar_h, color))
        # value label above the bar end, clear of the range line
        anchor = 'start' if est >= 0 else 'end'
        parts.append('<text x="%.1f" y="%.1f" font-size="11" fill="%s"%s '
                     'text-anchor="%s">%+.0f%%</text>' % (
                         x1 + (4 if est >= 0 else -4), cy - bar_h / 2 - 3,
                         color,
                         ' font-weight="bold"' if bold else "",
                         anchor, est))
    parts.append('<text x="10" y="%d" font-size="11" fill="#777">Bars: '
                 'estimated percent change. Thin lines: range consistent '
                 'with the data (95%% interval).</text>' % (h - 24))
    parts.append('<text x="10" y="%d" font-size="11" fill="#777">The '
                 'partial closure is shown but not part of the average.'
                 '</text>' % (h - 10))
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    with open(SYNTH) as f:
        synth = json.load(f)
    svg = render(synth)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(svg)
    print(OUT)


if __name__ == "__main__":
    main()
