"""Daily weather aggregates from v2 per-report records, with documented rules.

AGGREGATION RULES (deliberate, documented):
1. Hourly step: group reports by exact UTC hour. Within an hour pick ONE report:
   the last regular report (FM-15 METAR for ISD; IEM report_type=3 rows are all
   METAR); SPECI (FM-16) only when no regular report exists in that hour. ALL
   fields, including precip, come from that picked report; another report in the
   hour is consulted for precip ONLY when the picked report has no usable 1h
   value (then the last usable one wins). One precip value per UTC hour, so no
   intra-hour double counting; a SPECI's 1h accumulation window can be offset a
   few minutes from the UTC hour - accepted, documented. The fall-DST repeat
   local hour is NOT special-cased at hourly level because the key is the UTC
   hour, which never repeats.
   (Why picked-report-first: v1 of this script scanned all reports in the hour
   and took the last usable precip, which let a post-METAR SPECI carrying 0.0
   with QC=2 (suspect) override the :51 METAR's measured value in 35 hours,
   biasing the annual total 60.9mm LOW.)
2. QC handling (ISD format document, NCEI, numeric quality code domain):
   QC 0/1/4/5/9 = passed checks (9 = gross-limits pass when element present) -> valid.
   QC 2 = Suspect -> kept in primary series, flagged; sensitivity series excludes.
   QC 3 = Erroneous -> treated as MISSING (never contributes a value).
   IEM p01i carries no per-report QC code; values used as delivered by IEM.
3. Daily step: day = America/New_York local date (matches station_day panels).
   - precip_mm_day = sum of hourly precip over the day's UTC hours. Multi-hour
     AA1 records (period 3/6/24h) never enter hourly precip; their full depth is
     added to the local date containing the report end time (rare: 3 records in
     2024, all 24h SOD-excluded -> effectively zero; see audit).
   - A day is precip_partial when any of its UTC hours lacks a valid precip value
     (no report, or QC=3 erroneous, or multi-hour-period record with no 1h value).
     Missing hours are never zero-filled.
   - temp_mean_c = mean of hourly temps present; temp hours missing -> counted.
   - snow_flag = any wx code containing 'SN' that day (presence proxy only).
   - Fall-back days have 25 UTC hours; spring-forward 23; counts are explicit.

Outputs results/weather_knyc_daily_{2024,2026}.json plus a balance check vs
closure windows when run with --balance.
"""
import json, os, sys
from collections import defaultdict
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("America/New_York")


def expected_utc_hours(ds):
    """UTC hours whose America/New_York local date is ds: 24 normally,
    23 on spring-forward, 25 on fall-back."""
    d = date.fromisoformat(ds)
    start = datetime(d.year, d.month, d.day, tzinfo=LOCAL).astimezone(timezone.utc)
    e = d + timedelta(days=1)
    end = datetime(e.year, e.month, e.day, tzinfo=LOCAL).astimezone(timezone.utc)
    return int((end - start).total_seconds() // 3600)

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
GOOD_QC = {"0", "1", "4", "5", "9"}
SUSPECT_QC = {"2"}
BAD_QC = {"3", "6", "7"}


def load_reports(year):
    p = os.path.join(ROOT, "results", "weather_knyc_reports_%d.json" % year)
    return json.load(open(p))["records"]


def hourly_series(records):
    """One value-set per UTC hour. Prefer last regular report (FM-15 / METAR);
    SPECI = FM-16 (ISD) or SPECI (IEM) used only when no regular report exists."""
    REGULAR = {"FM-15", "METAR"}
    by_hour = defaultdict(list)
    for r in records:
        by_hour[r["ts_utc"][:13]].append(r)
    out = {}
    hour_local = {}
    for hour, rs in by_hour.items():
        hour_local[hour] = rs[-1]["local_date"]
        regular = [r for r in rs if r.get("report_type") in REGULAR]
        pick = (regular or rs)[-1]
        def usable(r, excl_suspect=False):
            if r.get("precip_mm_1h") is None:
                return False
            qc = r.get("precip_qc")
            if qc is None:  # IEM rows carry no QC
                return True
            if qc in BAD_QC:
                return False
            if excl_suspect and qc in SUSPECT_QC:
                return False
            return True

        def hour_precip(excl_suspect):
            if usable(pick, excl_suspect):
                return pick["precip_mm_1h"]
            cand = [r for r in rs if usable(r, excl_suspect)]
            return cand[-1]["precip_mm_1h"] if cand else None

        out[hour] = {
            "temp_c": pick["temp_c"],
            "wind_ms": pick["wind_ms"],
            "wx": pick["wx"],
            "precip_mm": hour_precip(False),
            "precip_mm_nosuspect": hour_precip(True),
            "n_reports": len(rs),
        }
    return out, hour_local


def daily_table(year):
    records = load_reports(year)
    hours, hour_local = hourly_series(records)
    days = defaultdict(list)
    for hour, v in hours.items():
        days[hour_local[hour]].append((hour, v))
    table = {}
    for ds, items in sorted(days.items()):
        temps = [v["temp_c"] for _, v in items if v["temp_c"] is not None]
        prec = [v["precip_mm"] for _, v in items]
        prec_ns = [v["precip_mm_nosuspect"] for _, v in items]
        n_missing_prec = sum(1 for p in prec if p is None)
        wx_all = " ".join(v["wx"] or "" for _, v in items)
        exp = expected_utc_hours(ds)
        table[ds] = {
            "utc_hours_present": len(items),
            "expected_utc_hours": exp,
            "boundary_or_gap_partial": len(items) < exp,
            "temp_mean_c": round(sum(temps) / len(temps), 2) if temps else None,
            "temp_hours_missing": len(items) - len(temps),
            "precip_mm_day": round(sum(p for p in prec if p is not None), 2),
            "precip_mm_day_nosuspect": round(sum(p for p in prec_ns if p is not None), 2),
            "precip_hours_missing": n_missing_prec,
            "precip_partial": n_missing_prec > 0,
            "snow_flag": "SN" in wx_all,
            "rain_day_1mm": sum(p for p in prec if p is not None) >= 1.0,
        }
    return table


def balance(year, table, closed_days, label, other_filter=None):
    """Crude confound check: closure days vs comparable other days.
    other_filter restricts the comparison set (season / day-of-week matched).
    No causal claim: descriptive comparison of citywide daily weather."""
    closed = set(closed_days)
    a = [table[d] for d in closed if d in table]
    b = [table[d] for d in table
         if d not in closed and (other_filter is None or other_filter(date.fromisoformat(d)))]
    def stats(rows):
        if not rows:
            return {}
        pr = sorted(r["precip_mm_day"] for r in rows)
        tp = sorted(r["temp_mean_c"] for r in rows if r["temp_mean_c"] is not None)
        return {
            "n_days": len(rows),
            "rain_day_share_ge1mm": round(sum(r["rain_day_1mm"] for r in rows) / len(rows), 3),
            "precip_median_mm": pr[len(pr) // 2],
            "precip_max_mm": pr[-1],
            "temp_mean_c_avg": round(sum(tp) / len(tp), 1) if tp else None,
            "snow_days": sum(r["snow_flag"] for r in rows),
            "partial_precip_days": sum(r["precip_partial"] for r in rows),
        }
    return {"label": label, "closure_days": stats(a), "other_days": stats(b)}


def closure_days_2024():
    """Full closed days only, per official phase times (partial boundary days excluded)."""
    out = []
    for a, b in [(date(2024, 6, 29), date(2024, 7, 4)),
                 (date(2024, 7, 6), date(2024, 8, 10)),
                 (date(2024, 8, 13), date(2024, 9, 2))]:
        d = a
        while d <= b:
            out.append(d.isoformat())
            d += timedelta(days=1)
    return out


def closure_weekends_2026():
    det = json.load(open(os.path.join(ROOT, "results", "g_closure_detection.json")))
    out = set()
    for w in det["weekends"]:
        sat = date.fromisoformat(w["weekend_start"])
        if sat.year != 2026:
            continue
        out.add(sat.isoformat())
        out.add((sat + timedelta(days=1)).isoformat())
    return sorted(out)


def main():
    for year in (2024, 2025, 2026):
        table = daily_table(year)
        dest = os.path.join(ROOT, "results", "weather_knyc_daily_%d.json" % year)
        json.dump({"rules": __doc__.split("Outputs")[0], "days": table},
                  open(dest, "w"), indent=1)
        print(dest, len(table), "days")
    checks = []
    t24 = json.load(open(os.path.join(ROOT, "results", "weather_knyc_daily_2024.json")))["days"]
    summer = lambda d: date(2024, 6, 1) <= d <= date(2024, 9, 30)
    checks.append(balance(2024, t24, closure_days_2024(),
                          "E1 full-closed days vs non-closure days Jun-Sep 2024 (season-restricted)",
                          other_filter=summer))
    t26 = json.load(open(os.path.join(ROOT, "results", "weather_knyc_daily_2026.json")))["days"]
    weekend = lambda d: d.weekday() in (5, 6)
    checks.append(balance(2026, t26, closure_weekends_2026(),
                          "detected 2026 closure weekend days vs other 2026 Sat/Sun (day-type matched)",
                          other_filter=weekend))
    # 2025 study cohort: the 4 Jul-Aug closure weekend days vs other Jun-Sep 2025 Sat/Sun
    t25 = json.load(open(os.path.join(ROOT, "results", "weather_knyc_daily_2025.json")))["days"]
    cohort = []
    for sat in (date(2025, 7, 26), date(2025, 8, 2), date(2025, 8, 9), date(2025, 8, 16)):
        cohort += [sat.isoformat(), (sat + timedelta(days=1)).isoformat()]
    summer25 = lambda d: date(2025, 6, 1) <= d <= date(2025, 9, 30) and d.weekday() in (5, 6)
    checks.append(balance(2025, t25, cohort,
                          "2025 study cohort closure weekend days vs other Jun-Sep 2025 Sat/Sun (descriptive)",
                          other_filter=summer25))
    dest = os.path.join(ROOT, "results", "weather_closure_balance.json")
    json.dump(checks, open(dest, "w"), indent=1)
    print(dest)
    print(json.dumps(checks, indent=1))


if __name__ == "__main__":
    main()
