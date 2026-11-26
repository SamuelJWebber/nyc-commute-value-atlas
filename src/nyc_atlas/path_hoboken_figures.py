"""A49 figures: daily treated-vs-control log1p means and weekly gap path."""
import json, math
from pathlib import Path
from datetime import date, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ROOT = Path(__file__).resolve().parent.parent.parent
MONTHS = ["jc202501", "jc202502", "jc202503"]
W0, W1 = date(2025, 1, 1), date(2025, 3, 31)
CLOSE0, CLOSE1 = date(2025, 1, 31), date(2025, 2, 24)
PARTIAL = {date(2025, 2, 25)}
TERMINAL = (40.73497, -74.02916)
RADIUS = 250


def hav(a, b, c, d):
    R = 6371000.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


panels, coords = {}, {}
for m in MONTHS:
    d = json.load(open(ROOT / f"results/station_day_{m}.json"))
    for n, info in d["stations"].items():
        panels.setdefault(n, {}).update(info["days"])
        prev = coords.get(n)
        first = min(info["first_active"], prev[2]) if prev else info["first_active"]
        coords[n] = (info["lat"], info["lng"], first)

days = []
d = W0
while d <= W1:
    days.append(d)
    d += timedelta(days=1)

treated, controls = [], []
for n, (lat, lng, first) in coords.items():
    if n not in panels or lat is None or first > W0.isoformat():
        continue
    dist = hav(lat, lng, *TERMINAL)
    if dist <= RADIUS:
        treated.append(n)
    elif dist > 1000:
        controls.append(n)

def series(names):
    out = []
    for d in days:
        vals = [math.log1p(panels[n][d.isoformat()]["rides"]) for n in names
                if d.isoformat() in panels[n]]
        out.append(sum(vals) / len(vals) if vals else float("nan"))
    return out

t_ser, c_ser = series(treated), series(controls)

fig, ax = plt.subplots(figsize=(9, 4.5), dpi=150)
ax.axvspan(CLOSE0, CLOSE1, color="0.85", zorder=0)
ax.plot(days, t_ser, color="#c0392b", lw=1.6,
        label=f"Hoboken Terminal stations (n={len(treated)})")
ax.plot(days, c_ser, color="#2c3e50", lw=1.2, alpha=0.85,
        label=f"Jersey City system controls >1km (n={len(controls)})")
ax.set_ylabel("mean log1p(daily departures)")
ax.set_title("A49 (exploratory): PATH Hoboken closure 2025-01-31 to 2025-02-24 (shaded)")
ax.legend(frameon=False, fontsize=8)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
fig.tight_layout()
fig.savefig(ROOT / "results/figures/a49_hoboken_daily_means.png")
plt.close(fig)

inf = json.load(open(ROOT / "results/path_hoboken_2025_inference_r250.json"))
path = inf["weekly_gap_path"]
labels = [r["iso_week"] for r in path]
gaps = [r["gap"] for r in path]
ndays = [r["n_days"] for r in path]
# Closure days per ISO week, derived from the official window (not hardcoded).
from datetime import timedelta
week_days = {}
d = W0
while d <= W1:
    if d not in PARTIAL:
        iso = d.isocalendar()
        week_days.setdefault(f"{iso[0]}-W{iso[1]:02d}", []).append(d)
    d += timedelta(days=1)
closure_days = [sum(1 for d in week_days.get(w, []) if CLOSE0 <= d <= CLOSE1) for w in labels]
colors = ["#c0392b" if c >= 3 else "#2c3e50" for c in closure_days]
fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
bars = ax.bar(labels, gaps, color=colors)
for bar, n, c in zip(bars, ndays, closure_days):
    note = f"{n}d" + (f", {c} cl" if c else "")
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.03, note,
            ha="center", va="bottom", fontsize=5.5, color="0.35")
ax.axhline(0, color="black", lw=0.8)
ax.set_ylim(0, max(gaps) * 1.18)
ax.set_ylabel("weekly mean log1p gap (treated - controls)")
ax.set_title("A49 (exploratory): weekly treated-minus-control gap\n"
             "red = weeks with 3+ closure days (2025-01-31 to 2025-02-24); "
             "labels: days in week, closure days", fontsize=10)
ax.tick_params(axis="x", labelsize=7, rotation=45)
fig.tight_layout()
fig.savefig(ROOT / "results/figures/a49_hoboken_weekly_gap.png")
plt.close(fig)
print("treated:", treated, "controls:", len(controls))
