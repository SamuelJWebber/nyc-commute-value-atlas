"""Detect actual G-train closure weekends from MTA hourly ridership.

Method (replicating NYCuriosity's published approach on our own pull):
- Ten G-only station complexes (no other line serves them):
  21 St (282), Greenpoint Av (283), Nassau Av (284), Broadway (286),
  Flushing Av (287), Myrtle-Willoughby Avs (288), Bedford-Nostrand Avs (289),
  Classon Av (290), Clinton-Washington Avs (291), Fulton St (292).
- Daily entries per complex = sum(ridership) over hours, payment methods,
  fare classes (entries only; transfers are a separate column and excluded).
- A station-day is CLOSED when entries < 15% of that station's median for
  the same weekday in the same year.
- A weekend is a CLOSURE weekend when >= 2 stations are closed on the
  Saturday or Sunday. Holiday weekends dip to 50-65% of median and are not
  counted (15% threshold is far below that).
- Segment classification (NYCuriosity's definitions):
  all six north-end stations dark (21 St..Bedford-Nostrand)
      -> "Court Sq to Bedford-Nostrand"
  only 21 St + Greenpoint Av dark -> "Court Sq to Nassau Av"
  Classon/Clinton-Washington/Fulton dark -> "Bedford-Nostrand to Hoyt-Schermerhorn"
  Work south of Hoyt-Schermerhorn (F-shared) is NOT detectable this way;
  counts are a floor.

Sources (Socrata, no token; chunked monthly to avoid scan timeouts):
  2024: https://data.ny.gov/resource/wujg-7c2s.json (MTA Subway Hourly
        Ridership 2020-2024)
  2025-2026: https://data.ny.gov/resource/5wq4-mkjj.json (Beginning 2025)

Output: results/g_closure_detection.json
"""
import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, timedelta

from nyc_atlas.fetch import USER_AGENT

COMPLEX_IDS = ["282", "283", "284", "286", "287", "288", "289", "290", "291", "292"]
DATASETS = {
    "wujg-7c2s": [(2024, m) for m in range(1, 13)],
    "5wq4-mkjj": [(2025, m) for m in range(1, 13)] + [(2026, m) for m in range(1, 12)],
}


def month_range(y, m):
    first = date(y, m, 1)
    last = date(y + (m == 12), (m % 12) + 1, 1)
    return first.isoformat(), last.isoformat()


def pull_month(dataset, y, m, retries=3):
    start, end = month_range(y, m)
    where = (
        f"transit_timestamp between '{start}T00:00:00' and '{end}T00:00:00'"
        f" AND station_complex_id in ({','.join(repr(c) for c in COMPLEX_IDS)})"
    )
    params = {
        "$select": "date_trunc_ymd(transit_timestamp) as day, station_complex, sum(ridership) as entries",
        "$where": where,
        "$group": "day, station_complex",
        "$limit": "5000",
    }
    url = f"https://data.ny.gov/resource/{dataset}.json?" + urllib.parse.urlencode(params)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            return json.load(urllib.request.urlopen(req, timeout=90))
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))


CACHE = "/tmp/g_closure_pulls.jsonl"


def main():
    import os
    done = set()
    if os.path.exists(CACHE):
        for line in open(CACHE):
            rec = json.loads(line)
            done.add((rec["dataset"], rec["month"]))
    cache_f = open(CACHE, "a")
    # entries[station][day] = float
    entries = defaultdict(dict)
    pulls = []
    for dataset, months in DATASETS.items():
        for y, m in months:
            # skip future months
            if date(y, m, 1) > date(2026, 11, 25):
                continue
            key = (dataset, f"{y}-{m:02d}")
            if key in done:
                continue
            rows = pull_month(dataset, y, m)
            cache_f.write(json.dumps({"dataset": dataset, "month": key[1], "rows": rows}) + "\n")
            cache_f.flush()
            print(f"{dataset} {y}-{m:02d}: {len(rows)} rows", flush=True)
    cache_f.close()
    for line in open(CACHE):
        rec = json.loads(line)
        pulls.append({"dataset": rec["dataset"], "month": rec["month"], "rows": len(rec["rows"])})
        for r in rec["rows"]:
            day = r["day"][:10]
            entries[r["station_complex"]][day] = entries[r["station_complex"]].get(day, 0.0) + float(r["entries"])

    # weekday medians per station per year
    closed_days = defaultdict(set)  # station -> set of closed days
    for station, days in entries.items():
        by_wd_year = defaultdict(list)
        for d, v in days.items():
            dt = date.fromisoformat(d)
            by_wd_year[(dt.year, dt.weekday())].append(v)
        medians = {}
        for k, vals in by_wd_year.items():
            vals = sorted(vals)
            medians[k] = vals[len(vals) // 2]
        for d, v in days.items():
            dt = date.fromisoformat(d)
            med = medians[(dt.year, dt.weekday())]
            if med > 0 and v < 0.15 * med:
                closed_days[station].add(d)

    # weekend classification
    north6 = ["21 St (G)", "Greenpoint Av (G)", "Nassau Av (G)", "Broadway (G)",
              "Flushing Av (G)", "Myrtle-Willoughby Avs (G)"]
    south3 = ["Classon Av (G)", "Clinton-Washington Avs (G)", "Fulton St (G)"]
    weekends = []
    d0 = date(2024, 1, 5)  # first Friday anchor loop over Sat/Sun
    d = date(2024, 1, 6)
    today = date(2026, 11, 25)
    while d <= today:
        if d.weekday() == 5:  # Saturday
            wk = [d.isoformat(), (d + timedelta(days=1)).isoformat()]
            closed = set()
            for s, ds in closed_days.items():
                if any(day in ds for day in wk):
                    closed.add(s)
            if len(closed) >= 2:
                n_north = sum(1 for s in north6 if s in closed)
                n_south = sum(1 for s in south3 if s in closed)
                if n_north == 6:
                    seg = "Court Sq to Bedford-Nostrand"
                elif n_north >= 2 and "Bedford-Nostrand Avs (G)" not in closed:
                    seg = "Court Sq to Nassau Av (partial north)"
                elif n_south >= 2 and n_north == 0:
                    seg = "Bedford-Nostrand to Hoyt-Schermerhorn"
                else:
                    seg = f"mixed ({n_north} north, {n_south} south)"
                weekends.append({
                    "weekend_start": wk[0],
                    "weekend_end": wk[1],
                    "n_stations_closed": len(closed),
                    "stations_closed": sorted(closed),
                    "segment": seg,
                })
        d += timedelta(days=1)

    out = {
        "method": __doc__.strip().splitlines()[0],
        "complex_ids": COMPLEX_IDS,
        "pulls": pulls,
        "n_closure_weekends": len(weekends),
        "weekends": weekends,
    }
    with open("results/g_closure_detection.json", "w") as f:
        json.dump(out, f, indent=1)
    print(f"\nclosure weekends detected: {len(weekends)}")
    for w in weekends:
        print(w["weekend_start"], w["segment"], f"({w['n_stations_closed']} stations)")


if __name__ == "__main__":
    main()
