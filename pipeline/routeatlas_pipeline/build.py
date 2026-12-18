"""Assemble the app's data files (see the data contract in the implementation plan)."""
from __future__ import annotations

import datetime as dt
import json
import zlib
from pathlib import Path

from .geo import distance_km, estimate_block_minutes

BUCKETS = 32
MAX_CHANGES = 500


def bucket_of(code: str) -> int:
    return zlib.crc32(code.encode()) % BUCKETS


def next_refresh_date(today: dt.date) -> str:
    if today.day < 15:
        return dt.date(today.year, today.month, 15).isoformat()
    y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return dt.date(y, m, 1).isoformat()


def _route_keys(routes_rows: list[dict]) -> set[tuple[str, str, str]]:
    return {(r["a"], r["b"], s["al"]) for r in routes_rows for s in r["s"]}


def _block(sched: dict | None, origin: str, dest: str):
    stats = ((sched or {}).get(origin) or {}).get(dest) or {}
    star = stats.get("*") or {}
    return star.get("bt")


def build_files(airports, countries, airlines, routes, schedules=None, climate=None, previous=None,
                now: dt.datetime | None = None, metros: dict | None = None, wiki_dates: dict | None = None,
                sources: dict | None = None, schedule_info: dict | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    metro_of = {code: m for m, codes in (metros or {}).items() for code in codes}
    wiki_dates = wiki_dates or {}

    route_rows, used_airports, used_airlines = [], set(), set()
    for (a, b), route in sorted(routes.items()):
        if a not in airports or b not in airports or not route.carriers:
            continue
        A, B = airports[a], airports[b]
        t, to = [], []
        for o, d, O, D in ((a, b, A, B), (b, a, B, A)):
            obs = _block(schedules, o, d)
            t.append(int(obs) if obs else estimate_block_minutes(O.lat, O.lon, D.lat, D.lon))
            to.append(1 if obs else 0)
        carriers = [{"al": al, "f": ci.flags, "bg": ci.begins, "en": ci.ends, "rs": ci.resumes}
                    for al, ci in sorted(route.carriers.items())]
        route_rows.append({"a": a, "b": b, "d": round(distance_km(A.lat, A.lon, B.lat, B.lon)),
                           "t": t, "to": to, "s": carriers})
        used_airports.update((a, b))
        used_airlines.update(route.carriers)

    airport_rows = []
    for code in sorted(used_airports):
        x = airports[code]
        airport_rows.append({"i": code, "c": x.icao, "n": x.name, "m": x.city, "cc": x.country, "ct": x.continent,
                             "la": round(x.lat, 4), "lo": round(x.lon, 4), "tz": x.tz, "el": x.elevation_ft,
                             "k": x.kind, "w": x.wiki_title, "we": wiki_dates.get(code), "g": metro_of.get(code)})

    wanted = set(used_airlines)
    wanted |= {airlines[k].parent for k in used_airlines if k in airlines and airlines[k].parent in airlines}
    airline_rows = [{"id": l.id, "n": l.name, "iata": l.iata, "icao": l.icao, "cc": l.country, "al": l.alliance,
                     "lc": 1 if l.lowcost else 0, "col": l.color, "web": l.website, "p": l.parent}
                    for k, l in sorted(airlines.items()) if k in wanted]

    files: dict = {
        "airports.json": airport_rows,
        "airlines.json": airline_rows,
        "routes.json": route_rows,
        "countries.json": {cc: countries[cc] for cc in sorted({a["cc"] for a in airport_rows}) if cc in countries},
    }
    buckets: list[dict] = [{} for _ in range(BUCKETS)]
    scheduled_routes = 0
    for origin, dests in sorted((schedules or {}).items()):
        if origin not in used_airports:
            continue
        kept = {d: v for d, v in sorted(dests.items()) if d in used_airports}
        if kept:
            buckets[bucket_of(origin)][origin] = kept
            scheduled_routes += len(kept)
    for i, b in enumerate(buckets):
        files[f"schedules/{i:02d}.json"] = b
    files["climate.json"] = {code: [v for month in climate[code] for v in month]
                             for code in sorted(used_airports) if climate and code in climate}

    prev_meta = (previous or {}).get("meta.json") or {}
    today = now.date().isoformat()
    n = 1
    if str(prev_meta.get("version", "")).startswith(today + "."):
        n = int(prev_meta["version"].split(".")[-1]) + 1
    files["meta.json"] = {
        "version": f"{today}.{n}", "built": now.replace(microsecond=0).isoformat(),
        "next": next_refresh_date(now.date()),
        "counts": {"airports": len(airport_rows), "airlines": len(airline_rows), "routes": len(route_rows),
                   "carrier_routes": sum(len(r["s"]) for r in route_rows), "scheduled_routes": scheduled_routes},
        "sources": sources or {}, "schedule": schedule_info or {},
    }
    if previous and previous.get("routes.json") is not None:
        old, new = _route_keys(previous["routes.json"]), _route_keys(route_rows)
        files["changes.json"] = {"since": prev_meta.get("built"),
                                 "added": [list(k) for k in sorted(new - old)][:MAX_CHANGES],
                                 "removed": [list(k) for k in sorted(old - new)][:MAX_CHANGES]}
    else:
        files["changes.json"] = {"since": None, "added": [], "removed": []}
    return files


def _dumps(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_files(out_dir, files: dict) -> None:
    out = Path(out_dir)
    for rel, data in files.items():
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, list):
            text = "[\n" + ",\n".join(_dumps(r) for r in data) + "\n]\n"
        elif isinstance(data, dict) and rel != "meta.json" and rel != "changes.json":
            text = "{\n" + ",\n".join(f"{_dumps(k)}:{_dumps(v)}" for k, v in sorted(data.items())) + "\n}\n"
        else:
            text = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)


def read_previous(out_dir) -> dict | None:
    out = Path(out_dir)
    if not (out / "routes.json").exists():
        return None
    prev = {}
    for name in ("routes.json", "airports.json", "meta.json"):
        p = out / name
        if p.exists():
            prev[name] = json.loads(p.read_text(encoding="utf-8"))
    return prev
