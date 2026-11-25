"""Hourly Central Park (KNYC) weather for the causal panels, v2.

v2 changes (Main's gates, 2026-11-25):
- One record per REPORT, keyed by exact UTC timestamp. Nothing is merged:
  SPECI (FM-16) reports and repeated local hours (fall DST) stay as their
  own records. Local date/hour are carried as derived fields only; any
  hourly aggregation happens at join time with an explicit rule.
- ISD AA1 liquid precip is used ONLY when the accumulation period is 1
  hour (period code "01"). Multi-hour accumulations (03/06/24) are
  recorded with their period but precip_mm_1h is null. SOD/SOM summary
  rows are excluded from the hourly record stream.
- AA1 QC flags are carried through, not silently dropped: 1/2 = passed
  (some) checks, 3 = suspect, 9 = not evaluated. QC=9 dominates this
  station (ASOS automated); values are present, so they are kept and
  flagged. Downstream can filter.
- IEM p01i is the 1-hour precip in inches from the same METAR stream;
  converted in -> mm via x25.4 (trace handled by the request as
  0.0001 in ~= 0.003 mm, a presence trace only).
- wx codes are a PRESENCE PROXY only (snow/rain occurred at some point
  near the report), never an accumulation measure.

Sources (unchanged):
- 2024: NOAA ISD global-hourly PDS CSV (noaa-global-hourly-pds bucket),
  station 725053-94728 KNYC. Bucket has no 2026 files (checked 2026-11-25).
- 2026: Iowa State IEM ASOS service (station NYC), same METAR stream.

Outputs:
- results/weather_knyc_reports_<year>.json: {records: [...]}
- results/weather_knyc_audit_<year>.json: missingness vs expected UTC
  hours, DST handling, per-closure-window coverage.
"""

import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def ny_local(dt_utc):
    """UTC datetime -> (local date str, local hour) handling US DST."""
    y = dt_utc.year
    mar = datetime(y, 3, 8, 7, tzinfo=timezone.utc)
    while mar.weekday() != 6:
        mar += timedelta(days=1)
    nov = datetime(y, 11, 1, 6, tzinfo=timezone.utc)
    while nov.weekday() != 6:
        nov += timedelta(days=1)
    off = -4 if mar <= dt_utc < nov else -5
    loc = dt_utc + timedelta(hours=off)
    return loc.strftime("%Y-%m-%d"), loc.hour


def rec(out, dt_utc, source, report_type, temp_c, wind_ms,
        precip_mm_1h, precip_period_h, precip_qc, wx):
    d, h = ny_local(dt_utc)
    out.append({
        "ts_utc": dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "local_date": d,
        "local_hour": h,
        "source": source,
        "report_type": report_type,
        "temp_c": temp_c,
        "wind_ms": wind_ms,
        "precip_mm_1h": precip_mm_1h,
        "precip_period_h": precip_period_h,
        "precip_qc": precip_qc,
        "wx": wx,
    })


def parse_isd(path, out):
    n_skip = {"SOD": 0, "SOM": 0, "other_period": 0}
    with open(path) as f:
        for row in csv.DictReader(f):
            rt = (row.get("REPORT_TYPE") or "").strip()
            if rt in ("SOD", "SOM"):
                n_skip[rt] += 1
                continue
            try:
                dt = datetime.strptime(row["DATE"], "%Y-%m-%dT%H:%M:%S").replace(
                    tzinfo=timezone.utc)
            except (ValueError, KeyError):
                continue
            temp_c = wind = None
            t = row.get("TMP", "")
            if t and not t.startswith("+9999"):
                temp_c = round(int(t.split(",")[0]) / 10.0, 1)
            w = row.get("WND", "")
            if w:
                parts = w.split(",")
                if len(parts) >= 4 and parts[3] != "9999":
                    wind = round(int(parts[3]) / 10.0, 1)
            precip = period_h = qc = None
            aa1 = row.get("AA1", "")
            if aa1:
                p = aa1.split(",")
                if len(p) >= 3:
                    period_h = p[0]
                    qc = p[2]
                    if p[0] == "01" and p[1] not in ("9999", ""):
                        precip = round(int(p[1]) / 10.0, 2)
                    else:
                        n_skip["other_period"] += 1
            rec(out, dt, "ISD-PDS", rt, temp_c, wind, precip, period_h, qc, None)
    return n_skip


def parse_iem(text, out):
    rdr = csv.DictReader(io.StringIO(text))
    for row in rdr:
        try:
            dt = datetime.strptime(row["valid"].strip(), "%Y-%m-%d %H:%M").replace(
                tzinfo=timezone.utc)
        except (ValueError, KeyError):
            continue

        def num(key):
            v = (row.get(key) or "").strip()
            if v in ("", "M"):
                return None
            try:
                return float(v)
            except ValueError:
                return None

        temp_f = num("tmpf")
        temp_c = round((temp_f - 32) * 5 / 9, 1) if temp_f is not None else None
        sknt = num("sknt")
        wind = round(sknt * 0.514444, 1) if sknt is not None else None
        p01i = num("p01i")
        precip = round(p01i * 25.4, 2) if p01i is not None else None
        wx = (row.get("wxcodes") or "").strip() or None
        rec(out, dt, "IEM-ASOS", "METAR", temp_c, wind, precip,
            "01" if precip is not None else None, None, wx)


def audit(records, year, closure_windows):
    hours = {}
    for r in records:
        hour_key = r["ts_utc"][:13]
        hours.setdefault(hour_key, []).append(r)
    if year == 2024:
        first = datetime(2024, 1, 1, tzinfo=timezone.utc)
        n_expected = 8784  # leap year
    elif year == 2025:
        first = datetime(2025, 1, 1, tzinfo=timezone.utc)
        n_expected = 8760
    else:
        first = datetime(2026, 1, 1, tzinfo=timezone.utc)
        n_expected = int((datetime(2026, 11, 26, tzinfo=timezone.utc) - first).total_seconds() // 3600)
    expected = {(first + timedelta(hours=i)).strftime("%Y-%m-%dT%H")
                for i in range(n_expected)}
    present = set(hours)
    missing = sorted(expected - present)
    multi = {k: len(v) for k, v in hours.items() if len(v) > 1}

    def in_windows(hour_key):
        hits = []
        dt = datetime.strptime(hour_key, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
        for name, lo, hi in closure_windows:
            if lo <= dt <= hi:
                hits.append(name)
        return hits

    missing_in_windows = {m: in_windows(m) for m in missing}
    missing_in_windows = {m: w for m, w in missing_in_windows.items() if w}
    # DST fall-back day: count distinct records on local repeat hour
    dst = {}
    for r in records:
        if r["local_date"] in ("2024-11-03", "2026-11-01") and r["local_hour"] == 1:
            dst.setdefault(r["local_date"], []).append(r["ts_utc"])
    precip_vals = [r["precip_mm_1h"] for r in records if r["precip_mm_1h"]]
    return {
        "year": year,
        "expected_utc_hours": n_expected,
        "utc_hours_with_any_report": len(present & expected),
        "missing_utc_hours": missing,
        "missing_in_closure_windows": missing_in_windows,
        "utc_hours_with_multiple_reports": len(multi),
        "total_reports": len(records),
        "dst_repeat_hour_records": {k: sorted(v) for k, v in dst.items()},
        "precip_nonzero_hours": sum(1 for v in precip_vals if v and v > 0.01),
        "precip_max_mm_1h": max(precip_vals) if precip_vals else None,
    }


def closure_windows():
    """(name, start_utc, end_utc) for E1 phases + detected 2026 weekends."""
    W = [
        ("E1-P1", datetime(2024, 6, 29, 1, 45, tzinfo=timezone.utc),
         datetime(2024, 7, 6, 1, 45, tzinfo=timezone.utc)),
        ("E1-P2", datetime(2024, 7, 6, 1, 45, tzinfo=timezone.utc),
         datetime(2024, 8, 12, 0, 30, tzinfo=timezone.utc)),
        ("E1-P3", datetime(2024, 8, 12, 8, 0, tzinfo=timezone.utc),
         datetime(2024, 9, 3, 9, 0, tzinfo=timezone.utc)),
    ]
    try:
        d = json.load(open(os.path.join(ROOT, "results", "g_closure_detection.json")))
        for w in d["weekends"]:
            if not (w["weekend_start"].startswith("2026") or w["weekend_start"].startswith("2025")):
                continue
            lo = datetime.strptime(w["weekend_start"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            hi = lo + timedelta(days=2)
            W.append(("wk-" + w["weekend_start"], lo, hi))
    except FileNotFoundError:
        pass
    return W


def main():
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "isd":
        out = []
        n_skip = parse_isd(sys.argv[2], out)
        year = int(sys.argv[3]) if len(sys.argv) > 3 else 2024
    else:
        year = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "iem" else 2026
        url = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"
               "station=NYC&data=tmpf&data=sknt&data=p01i&data=wxcodes&"
               "year1=%d&month1=1&day1=1&year2=%d&month2=12&day2=31&"
               "tz=Etc%%2FUTC&format=onlycomma&latlon=no&elev=no&"
               "missing=empty&trace=0.0001&direct=no&report_type=3") % (year, year)
        with urllib.request.urlopen(url, timeout=120) as r:
            text = r.read().decode()
        out = []
        parse_iem(text, out)
        n_skip = {}
    out.sort(key=lambda r: r["ts_utc"])
    dest = os.path.join(ROOT, "results", "weather_knyc_reports_%d.json" % year)
    json.dump({"station": "KNYC Central Park (725053-94728)",
               "source": ("NOAA ISD global-hourly PDS bucket, FM-15/FM-16 only"
                          if year == 2024 else
                          "Iowa State IEM ASOS service, station NYC, report_type=3 (METAR)"),
               "record_rule": "one record per report; UTC key; nothing merged",
               "units": {"temp_c": "C", "wind_ms": "m/s", "precip_mm_1h": "mm in 1h"},
               "pulled": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "skipped": n_skip,
               "records": out},
              open(dest, "w"))
    a = audit(out, year, closure_windows())
    dest_a = os.path.join(ROOT, "results", "weather_knyc_audit_%d.json" % year)
    json.dump(a, open(dest_a, "w"), indent=1)
    print(dest, len(out), "records")
    print(dest_a)
    print(json.dumps({k: (v if not isinstance(v, (list, dict)) else
                          (len(v) if isinstance(v, list) else v))
                      for k, v in a.items()}, indent=1))


if __name__ == "__main__":
    main()
