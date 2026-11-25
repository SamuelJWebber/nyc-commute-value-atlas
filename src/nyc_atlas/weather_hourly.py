"""Hourly Central Park (KNYC) weather for the causal panels.

Sources, both serving the same KNYC ASOS reports:
- 2024: NOAA ISD global-hourly PDS CSV (noaa-global-hourly-pds bucket). The
  bucket has no 2026 files yet, checked 25 Nov 2026.
- 2026: Iowa State IEM ASOS download service (station NYC), which carries
  the same METAR reports.

Output: results/weather_central_park_hourly_<year>.json
  { "YYYY-MM-DD": { "0".. "23": {"temp_c", "wind_ms", "precip_mm", "wx"} } }
Keys are America/New_York LOCAL date and hour (closures are announced in
local time), converted from the sources' UTC timestamps. Missing values are
null, never zero-filled. Hourly snowfall is not an ASOS field; wx codes
carry snow showers (SN) and AJ1 daily depth exists in ISD but is not joined
here.
"""

import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
NY = timezone(timedelta(hours=-4), "EDT")  # fixed below per date


def ny_local(dt_utc):
    """UTC datetime -> (local date str, local hour) handling DST."""
    # US DST 2024: Mar 10 - Nov 3; 2026: Mar 8 - Nov 1 (2am switches).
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


def put(out, dt_utc, temp_c, wind_ms, precip_mm, wx):
    d, h = ny_local(dt_utc)
    slot = out.setdefault(d, {}).setdefault(str(h),
        {"temp_c": None, "wind_ms": None, "precip_mm": None, "wx": None})
    if temp_c is not None:
        slot["temp_c"] = temp_c
    if wind_ms is not None:
        slot["wind_ms"] = wind_ms
    if precip_mm is not None:
        slot["precip_mm"] = precip_mm
    if wx:
        slot["wx"] = wx


def parse_isd(path, out):
    with open(path) as f:
        for row in csv.DictReader(f):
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
            precip = None
            aa1 = row.get("AA1", "")
            if aa1:
                p = aa1.split(",")
                if len(p) >= 2 and p[1] not in ("9999", ""):
                    precip = round(int(p[1]) / 10.0, 2)
            put(out, dt, temp_c, wind, precip, None)


def parse_iem(text, out):
    rdr = csv.DictReader(io.StringIO(text))
    for row in rdr:
        try:
            dt = datetime.strptime(row["valid"].strip(), "%Y-%m-%d %H:%M").replace(
                tzinfo=timezone.utc)
        except (ValueError, KeyError):
            continue
        def num(key, scale=1.0):
            v = (row.get(key) or "").strip()
            if v in ("", "M"):
                return None
            try:
                return round(float(v) * scale, 2)
            except ValueError:
                return None
        temp_f = num("tmpf")
        temp_c = round((temp_f - 32) * 5 / 9, 1) if temp_f is not None else None
        sknt = num("sknt")
        wind = round(sknt * 0.514444, 1) if sknt is not None else None
        p01i = num("p01i")
        precip = round(p01i * 25.4, 2) if p01i is not None else None
        wx = (row.get("wxcodes") or "").strip() or None
        put(out, dt, temp_c, wind, precip, wx)


def main():
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "isd":
        # 2024 from the already-downloaded ISD CSV
        out = {}
        parse_isd(sys.argv[2], out)
        year = "2024"
    else:
        url = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"
               "station=NYC&data=tmpf&data=sknt&data=p01i&data=wxcodes&"
               "year1=2026&month1=1&day1=1&year2=2026&month2=12&day2=31&"
               "tz=Etc%2FUTC&format=onlycomma&latlon=no&elev=no&"
               "missing=empty&trace=0.0001&direct=no&report_type=3")
        with urllib.request.urlopen(url, timeout=120) as r:
            text = r.read().decode()
        out = {}
        parse_iem(text, out)
        year = "2026"
    dest = os.path.join(ROOT, "results",
                        "weather_central_park_hourly_%s.json" % year)
    json.dump({"station": "KNYC Central Park",
               "source": ("NOAA ISD global-hourly (PDS bucket)"
                          if year == "2024" else
                          "Iowa State IEM ASOS service, station NYC"),
               "units": {"temp_c": "C", "wind_ms": "m/s", "precip_mm": "mm/h"},
               "timezone": "America/New_York local date/hour keys",
               "pulled": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "hours": out},
              open(dest, "w"))
    days = len(out)
    hours = sum(len(v) for v in out.values())
    print(dest, days, "days,", hours, "hourly records")


if __name__ == "__main__":
    main()
