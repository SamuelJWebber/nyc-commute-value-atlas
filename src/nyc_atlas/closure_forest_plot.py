"""Forest plot of the cross-event closure synthesis (stdlib SVG).

Reads results/closure_synthesis_2026-11-26.json (offline) and writes
docs/figures/closure_synthesis_forest.svg: one row per primary event
(CI whiskers, precision-sized marker, segment color) plus summary rows
for the north pools. Associations, not established causal effects -
the label says so on the figure.
"""

import json
import math
import os

HERE = os.path.dirname(__file__)
SYNTH = os.path.join(HERE, "..", "..", "results",
                     "closure_synthesis_2026-11-26.json")
OUT = os.path.join(HERE, "..", "..", "docs", "figures",
                   "closure_synthesis_forest.svg")

X_LO, X_HI = -1.40, 0.90
W, H = 1180, 740
M_L, M_R, M_T, M_B = 240, 330, 60, 70

SEG_COLOR = {"north": "#1f5fa8", "south": "#c85a17",
             "clintonhill": "#777777"}


def xpix(v):
    return M_L + (v - X_LO) / (X_HI - X_LO) * (W - M_L - M_R)


def build_rows(synth):
    rows = []
    for ev in synth["event_table"]:
        seg = ev["segment"]
        label = ev["cohort"] + (" *" if ev["p_holm"] < 0.05 else "")
        rows.append({
            "kind": "event", "label": label, "segment": seg,
            "intensity": ev["intensity"],
            "est": ev["contrast"], "lo": ev["ci95"][0], "hi": ev["ci95"][1],
            "se": ev["contrast_se"],
        })
    # summary rows
    north = synth["pools"]["north"]
    fe = north["fixed_effect"]
    rows.append({"kind": "pool", "label": "NORTH POOL (FE, k=12)",
                 "segment": "north", "est": fe["pooled"],
                 "lo": fe["ci95"][0], "hi": fe["ci95"][1],
                 "se": fe["se"]})
    sub = north["non_overlapping_subset"]["fixed_effect"]
    rows.append({"kind": "pool", "label": "north non-overlapping subset (k=6)",
                 "segment": "north", "est": sub["pooled"],
                 "lo": sub["ci95"][0], "hi": sub["ci95"][1],
                 "se": sub["se"]})
    return rows


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(synth):
    return _render(synth)


def render_compact(synth):
    """Narrow layout for phone-width pages (readable at ~390px)."""
    global W, H, M_L, M_R, M_T, M_B, X_LO, X_HI
    old = (W, H, M_L, M_R, M_T, M_B, X_LO, X_HI)
    W, H, M_L, M_R, M_T, M_B = 520, 740, 150, 120, 50, 100
    try:
        return _render(synth, compact=True)
    finally:
        W, H, M_L, M_R, M_T, M_B, X_LO, X_HI = old


def _render(synth, compact=False):
    rows = build_rows(synth)
    if compact:
        for r in rows:
            if r['label'].startswith('NORTH POOL'):
                r['label'] = 'NORTH POOL (k=12)'
            elif r['label'].startswith('north non-overlapping'):
                r['label'] = 'north non-overlap (k=6)'
    n = len(rows)
    row_h = (H - M_T - M_B) / (n + 1)
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" '
                 'height="%d" font-family="Helvetica, Arial, sans-serif">'
                 % (W, H))
    parts.append('<rect width="%d" height="%d" fill="white"/>' % (W, H))
    title = ('Closure weekends: 16 events + north pools' if compact else
             'G weekend closures: design-corrected associations '
             '(log1p rides), 16 events + north pools')
    parts.append('<text x="%d" y="26" font-size="%d" font-weight="bold">'
                 '%s</text>' % (10 if compact else M_L, 14 if compact else 17, title))
    sub = ('Associations, not causal effects. * = Holm p &lt; 0.05 (16).'
           if compact else
           'Associations (proxy/corroborated exposures, post-hoc '
           'contrast) - not established causal effects. '
           '* = Holm p &lt; 0.05, family of 16.')
    parts.append('<text x="%d" y="44" font-size="%d" fill="#555">%s</text>'
                 % (10 if compact else M_L, 11 if compact else 12, sub))
    # zero line + gridlines
    for v in [-1.0, -0.5, 0.0, 0.5]:
        x = xpix(v)
        parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" '
                     'stroke="%s" stroke-width="1"/>' % (
                         x, M_T - 10, x, H - M_B + 10,
                         "#333333" if v == 0 else "#dddddd"))
        parts.append('<text x="%.1f" y="%d" font-size="11" fill="#666" '
                     'text-anchor="middle">%+.1f</text>' % (
                         x, H - M_B + 28, v))
    max_se = max(r["se"] for r in rows if r["kind"] == "event")
    y = M_T + row_h / 2
    for r in rows:
        color = SEG_COLOR.get(r["segment"], "#444")
        dash = (' stroke-dasharray="4,3"'
                if r.get("intensity") == "partial" else "")
        weight = ' font-weight="bold"' if r["kind"] == "pool" else ""
        parts.append('<text x="%d" y="%.1f" font-size="12" fill="%s"%s '
                     'text-anchor="end">%s</text>' % (
                         M_L - 10, y + 4, color, weight, esc(r["label"])))
        # CI whiskers
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                     'stroke="%s" stroke-width="%d"%s/>' % (
                         xpix(max(r["lo"], X_LO)), y,
                         xpix(min(r["hi"], X_HI)), y, color,
                         3 if r["kind"] == "pool" else 2, dash))
        # marker: events circle sized by precision; pools diamond
        if r["kind"] == "event":
            rad = 4.0 + 9.0 * (1.0 - r["se"] / max_se)
            parts.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"%s/>'
                         % (xpix(r["est"]), y, rad, color, dash))
        else:
            cx, half = xpix(r["est"]), 9.0
            parts.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f '
                         '%.1f,%.1f" fill="%s"/>' % (
                             cx, y - half, xpix(r["hi"]), y, cx, y + half,
                             xpix(r["lo"]), y, color))
        if compact:
            parts.append('<text x="%d" y="%.1f" font-size="11" fill="#333">'
                         '%+.2f</text>' % (W - M_R + 20, y + 4, r["est"]))
        else:
            parts.append('<text x="%d" y="%.1f" font-size="11" fill="#333">'
                         '%+.3f [%+.3f, %+.3f]</text>' % (
                             W - M_R + 12, y + 4, r["est"], r["lo"],
                             r["hi"]))
        y += row_h
    notes = ['South events not pooled (Q p=0.008).',
             'clintonhill and the partial closure are standalone.',
             'Pooled SEs assume cross-event independence;',
             'not cluster-robust across events.'] if compact else [
             'South events not pooled (Q p=0.008). clintonhill and the '
             'partial closure are standalone.',
             'Pooled SEs assume cross-event independence; they are not '
             'cluster-robust across events.']
    ny = H - 12 * len(notes) + 2
    for k, t in enumerate(notes):
        parts.append('<text x="%d" y="%d" font-size="11" fill="#555">%s'
                     '</text>' % (10 if compact else M_L, ny + 12 * k, t))
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    with open(SYNTH) as fh:
        synth = json.load(fh)
    svg = render(synth)
    with open(OUT.replace(".svg", "_compact.svg"), "w") as fh:
        fh.write(render_compact(synth))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        fh.write(svg)
    print("wrote", OUT, len(svg), "bytes")


if __name__ == "__main__":
    main()
