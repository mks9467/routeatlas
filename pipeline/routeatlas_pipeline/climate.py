"""Monthly climate normals per airport from NASA POWER (public domain).

Average high/low come from T2M +/- T2M_RANGE/2. The climatology T2M_MAX/T2M_MIN
parameters are monthly extremes and must not be used for "average high".
"""
from __future__ import annotations

import sys

POWER_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
PARAMS = "T2M,T2M_RANGE,PRECTOTCORR,CLOUD_AMT"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
LAPSE_C_PER_M = 0.0065
FT = 0.3048


def fetch_point(http, lat: float, lon: float) -> dict:
    return http.get_json(POWER_URL, {
        "parameters": PARAMS, "community": "AG", "longitude": round(lon, 4),
        "latitude": round(lat, 4), "format": "JSON",
    })


def monthly(power_json: dict, airport_elev_ft: float | None) -> list[list[float]]:
    p = power_json["properties"]["parameter"]
    coords = power_json.get("geometry", {}).get("coordinates", [])
    grid_elev_m = coords[2] if len(coords) > 2 and coords[2] is not None else None
    shift = 0.0
    if grid_elev_m is not None and airport_elev_ft is not None:
        shift = -LAPSE_C_PER_M * (airport_elev_ft * FT - grid_elev_m)
    out = []
    for i, m in enumerate(MONTHS):
        mean, rng = p["T2M"][m], p["T2M_RANGE"][m]
        hi = round(mean + rng / 2 + shift, 1)
        lo = round(mean - rng / 2 + shift, 1)
        pr = int(round(p["PRECTOTCORR"][m] * DAYS[i]))
        cl = int(round(p["CLOUD_AMT"][m]))
        out.append([hi, lo, pr, cl])
    return out


def refresh_climate(http, cache: dict, airports: dict, log=sys.stderr, checkpoint=None) -> dict:
    """Fetch normals only for airports missing from the cache; errors are listed, not fatal."""
    out = {k: v for k, v in cache.items() if not k.startswith("_")}
    errors = []
    todo = [a for code, a in sorted(airports.items()) if code not in out]
    for n, a in enumerate(todo, 1):
        try:
            out[a.iata] = monthly(fetch_point(http, a.lat, a.lon), a.elevation_ft)
        except Exception as e:  # keep going; a later refresh retries
            errors.append(a.iata)
            print(f"climate {a.iata}: {e}", file=log)
        if n % 100 == 0:
            print(f"climate {n}/{len(todo)}", file=log, flush=True)
            if checkpoint:
                checkpoint(out)
    if errors:
        out["_errors"] = errors
    return out
