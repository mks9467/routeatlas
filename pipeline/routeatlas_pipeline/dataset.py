"""End-to-end build: caches + curated data -> web/data files, guarded by the QA gate."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .airlines import build_airlines, load_curated
from .airports import KIND_RANK, assign_timezones, load_airports, load_metros, metro_names
from .build import build_files, read_previous, write_files
from .qa import qa_check
from .routes import OBSERVED_ONLY, CarrierInfo, Route, make_airport_resolver, merge_routes
from .wikitables import DestRow


def _read(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def sources_meta(today: str, wiki_dates: dict, schedule_info: dict) -> dict:
    return {
        "OurAirports": {"date": today, "license": "Public domain", "url": "https://ourairports.com/data/"},
        "Wikipedia": {"date": max(wiki_dates.values(), default=today), "license": "CC BY-SA 4.0",
                      "url": "https://en.wikipedia.org/"},
        "Wikidata": {"date": today, "license": "CC0 1.0", "url": "https://www.wikidata.org/"},
        "adsb.lol": {"date": schedule_info.get("to"), "license": "ODbL 1.0", "url": "https://www.adsb.lol/"},
        "NASA POWER": {"date": "2001–2025 climatology", "license": "Public domain",
                       "url": "https://power.larc.nasa.gov/"},
        "Natural Earth": {"date": "v5", "license": "Public domain", "url": "https://www.naturalearthdata.com/"},
    }


def apply_schedule_blob(routes: dict, blob: dict | None) -> None:
    """Fold tracking-derived flags and observed-only routes into the merged routes."""
    if not blob:
        return
    for key, per_carrier in (blob.get("flags") or {}).items():
        a, b = key.split("|")
        route = routes.get((a, b))
        if route:
            for al, bits in per_carrier.items():
                if al in route.carriers:
                    route.carriers[al].flags |= bits
    for a, b, al in blob.get("observed_only") or []:
        route = routes.setdefault((a, b), Route(a, b))
        route.carriers.setdefault(al, CarrierInfo(OBSERVED_ONLY))


def run_build(work_dir, cache_dir, curated_dir, out_dir, report_path, force: bool = False,
              now: dt.datetime | None = None) -> int:
    work_dir, cache_dir, out_dir = Path(work_dir), Path(cache_dir), Path(out_dir)
    now = now or dt.datetime.now(dt.timezone.utc)
    curated = load_curated(curated_dir)
    all_airports, countries = load_airports(work_dir / "airports.csv", work_dir / "countries.csv")
    rows_cache = _read(cache_dir / "wiki_rows.json", {})
    links = _read(cache_dir / "wiki_links.json", {})
    wd = _read(cache_dir / "wikidata.json", {})
    climate = _read(cache_dir / "climate.json", {})
    blob = _read(cache_dir / "schedules.json", None)
    titles_map = rows_cache.get("_titles", {})

    rows_by_airport, fetched, wiki_dates, title_to_iata = {}, set(), {}, {}
    ranked = sorted(all_airports.values(), key=lambda a: (not a.scheduled, KIND_RANK.get(a.kind, 9), a.iata))
    for a in ranked:
        if not a.wiki_title:
            continue
        canon = titles_map.get(a.wiki_title, a.wiki_title)
        title_to_iata.setdefault(canon, a.iata)
        title_to_iata.setdefault(a.wiki_title, a.iata)
        entry = rows_cache.get(canon)
        if entry and a.iata not in fetched and title_to_iata.get(canon) == a.iata:
            rows_by_airport[a.iata] = [DestRow(*r) for r in entry["rows"]]
            fetched.add(a.iata)
            wiki_dates[a.iata] = entry.get("ts")

    resolve_airport = make_airport_resolver(links, wd, title_to_iata, set(all_airports), curated["airport_titles"])
    refs = sorted({(r.airline_link, r.airline_text if not r.airline_link else None)
                   for rows in rows_by_airport.values() for r in rows}, key=lambda x: (x[0] or "", x[1] or ""))
    airlines, resolve_airline = build_airlines([(link, text or link) for link, text in refs], links, wd, curated)
    routes, unresolved = merge_routes(rows_by_airport, resolve_airport, resolve_airline, fetched)
    apply_schedule_blob(routes, blob)

    used = {code for pair in routes for code in pair}
    airports = {code: all_airports[code] for code in used if code in all_airports}
    assign_timezones(airports)
    metros_all = load_metros(Path(curated_dir) / "metros.yaml")
    names = metro_names(Path(curated_dir) / "metros.yaml")
    metros = {m: sorted(c for c in codes if c in airports) for m, codes in metros_all.items()}
    metros = {m: codes for m, codes in metros.items() if len(codes) >= 2}
    schedule_info = (blob or {}).get("info") or {}
    previous = read_previous(out_dir)
    files = build_files(airports, countries, airlines, routes, schedules=(blob or {}).get("schedules"),
                        climate=climate, previous=previous, now=now, metros=metros, wiki_dates=wiki_dates,
                        sources=sources_meta(now.date().isoformat(), {k: v for k, v in wiki_dates.items() if v},
                                             schedule_info),
                        schedule_info=schedule_info)
    files["metros.json"] = {m: {"n": names[m], "a": codes} for m, codes in sorted(metros.items())}
    report, ok = qa_check(files, previous, unresolved)
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(report, encoding="utf-8")
    if not ok and not force:
        print(report)
        return 2
    write_files(out_dir, files)
    (cache_dir / "route_codes.json").write_text(json.dumps(sorted(airports)), encoding="utf-8")
    print(f"built {len(files['routes.json'])} routes, {len(files['airports.json'])} airports, "
          f"{len(files['airlines.json'])} airlines; unresolved rows: {len(unresolved)}")
    return 0
