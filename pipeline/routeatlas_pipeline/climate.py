"""Monthly climate normals per airport from NASA POWER (public domain).

The cache keeps the raw grid-cell values; `normals()` turns them into average high/low
(T2M +/- T2M_RANGE/2), monthly rainfall and cloud cover for the airport's own elevation.
The climatology T2M_MAX/T2M_MIN parameters are monthly extremes and are never used.
"""
from __future__ import annotations

import sys

POWER_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
PARAMS = "T2M,T2M_RANGE,PRECTOTCORR,CLOUD_AMT"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
LAPSE_C_PER_M = 0.0065
WARMING_FACTOR = 0.5   # airports below their grid cell (coasts next to mountains): only half the correction
FT = 0.3048


def fetch_point(http, lat: float, lon: float) -> dict:
    return http.get_json(POWER_URL, {
        "parameters": PARAMS, "community": "AG", "longitude": round(lon, 4),
        "latitude": round(lat, 4), "format": "JSON",
    })


def raw_entry(power_json: dict) -> dict:
    p = power_json["properties"]["parameter"]
    coords = power_json.get("geometry", {}).get("coordinates", [])
    return {"g": coords[2] if len(coords) > 2 else None,
            "t": [p["T2M"][m] for m in MONTHS], "r": [p["T2M_RANGE"][m] for m in MONTHS],
            "p": [p["PRECTOTCORR"][m] for m in MONTHS], "c": [p["CLOUD_AMT"][m] for m in MONTHS]}


def normals(entry: dict, airport_elev_ft: float | None) -> list[list[float]]:
    shift = 0.0
    if entry.get("g") is not None and airport_elev_ft is not None:
        diff_m = airport_elev_ft * FT - entry["g"]
        shift = -LAPSE_C_PER_M * diff_m * (1.0 if diff_m > 0 else WARMING_FACTOR)
    out = []
    for i in range(12):
        mean, rng = entry["t"][i], entry["r"][i]
        out.append([round(mean + rng / 2 + shift, 1), round(mean - rng / 2 + shift, 1),
                    int(round(entry["p"][i] * DAYS[i])), int(round(entry["c"][i]))])
    return out


def refresh_climate(http, cache: dict, airports: dict, log=sys.stderr, checkpoint=None) -> dict:
    """Fetch raw normals for airports missing from the cache (or cached in an older format)."""
    out = {k: v for k, v in cache.items() if not k.startswith("_") and isinstance(v, dict)}
    errors = []
    todo = [a for code, a in sorted(airports.items()) if code not in out]
    for n, a in enumerate(todo, 1):
        try:
            out[a.iata] = raw_entry(fetch_point(http, a.lat, a.lon))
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
