"""Classify Citi Bike stations relative to the 2024 G train shutdown.

Groups (per treatment radius R):
- treated_phaseN: within R of a G stop closed in phase N
- not_yet_treated: within R of a G stop closed only in a later phase
- spillover_buffer: R-1000m of any G stop (excluded from controls)
- external_control: >1000m from every G stop

Caveats (recorded in output):
- Station activation uses first observed trip in tripdata (proxy, not verified install date).
- Station coords are modal observed coords; renames/relocations can blur identity.
"""
import json, math, sys
from pathlib import Path

def hav(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))

def main():
    root = Path(__file__).resolve().parent.parent.parent
    months = ["202405","202406","202407","202408","202409","202410"]
    universe = {}
    for m in months:
        d = json.load(open(root/f"results/station_day_{m}.json"))
        for name, info in d["stations"].items():
            u = universe.setdefault(name, {"lat": info["lat"], "lng": info["lng"],
                                           "first_active": info["first_active"],
                                           "last_active": info["last_active"]})
            u["first_active"] = min(u["first_active"], info["first_active"])
            u["last_active"] = max(u["last_active"], info["last_active"])
    g = json.load(open(root/"data/g_stops.json"))["stops"]
    phases = json.load(open(root/"data/g_2024_phases.json"))
    stop_phase = {}
    for ph in phases["phases"]:
        for s in ph["closed_stops"]:
            stop_phase[s] = min(stop_phase.get(s, 9), ph["phase"])
    RADII = [250, 500]
    out_stations = {}
    for name, u in universe.items():
        dists = sorted((hav(u["lat"], u["lng"], s["lat"], s["lon"]), sid, s["name"])
                       for sid, s in g.items())
        dmin, sid_near, name_near = dists[0]
        d_any = dmin  # nearest G stop overall
        rec = {"lat": u["lat"], "lng": u["lng"],
               "first_active": u["first_active"], "last_active": u["last_active"],
               "nearest_g_stop": name_near, "nearest_g_dist_m": round(dmin, 1),
               "roles": {}}
        for R in RADII:
            within = [(dd, sid2, nm2) for dd, sid2, nm2 in dists if dd <= R]
            if within:
                # every phase in which ANY within-radius stop is closed
                exposed = sorted({stop_phase[nm2] for _,_,nm2 in within})
                if len(exposed) == 1:
                    rec["roles"][str(R)] = f"g_proximate_phase{exposed[0]}"
                else:
                    rec["roles"][str(R)] = "g_proximate_multi_" + "".join(map(str, exposed))
                rec.setdefault("exposed_phases", {})[str(R)] = exposed
            elif d_any <= 1000:
                rec["roles"][str(R)] = "spillover_buffer"
            else:
                rec["roles"][str(R)] = "external_control"
        out_stations[name] = rec
    counts = {str(R): {} for R in RADII}
    for rec in out_stations.values():
        for R in RADII:
            r = rec["roles"][str(R)]
            counts[str(R)][r] = counts[str(R)].get(r, 0) + 1
    result = {
        "caveats": [
            "first_active = first observed trip in tripdata: activation proxy, not verified install/go-live date",
            "last_active = last observed trip: NOT evidence of closure/removal (sparse trips, gaps)",
            "station identity by name; renames/relocations may blur identity",
            "g_proximate_phaseN = within radius of a G stop whose first closure is phase N; becomes treated at that phase start",
        ],
        "radii_m": RADII, "spillover_buffer_outer_m": 1000,
        "counts": counts, "stations": out_stations,
    }
    json.dump(result, open(root/"results/g_station_classification.json", "w"), indent=1)
    print(json.dumps(counts, indent=1))

if __name__ == "__main__":
    main()
