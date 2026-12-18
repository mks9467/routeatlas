"""Command line: python -m routeatlas_pipeline <command>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .airports import assign_timezones, download_ourairports, load_airports, select_airports
from .http import Http

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "pipeline" / "work"
CACHE = ROOT / "pipeline" / "cache"


def read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def cmd_airports(args) -> int:
    a, c = download_ourairports(Http(), WORK)
    print(f"downloaded {a} and {c}")
    return 0


def load_selected_airports(route_codes: set[str] | None = None):
    if not (WORK / "airports.csv").exists():
        download_ourairports(Http(), WORK)
    all_airports, countries = load_airports(WORK / "airports.csv", WORK / "countries.csv")
    chosen = select_airports(all_airports, route_codes or set())
    assign_timezones(chosen)
    return all_airports, chosen, countries


def route_codes_from_cache() -> set[str]:
    routes = read_json(CACHE / "route_codes.json", [])
    return set(routes)


def cmd_climate(args) -> int:
    from .climate import refresh_climate

    _, chosen, _ = load_selected_airports(route_codes_from_cache())
    path = CACHE / "climate.json"
    cache = read_json(path, {})
    out = refresh_climate(Http(min_interval=args.interval), cache, chosen,
                          checkpoint=lambda o: write_json(path, o))
    write_json(path, out)
    print(f"climate: {len([k for k in out if not k.startswith('_')])} airports, errors: {len(out.get('_errors', []))}")
    return 0


def cmd_wiki(args) -> int:
    from .wikirefresh import wiki_refresh, wiki_shard

    _, chosen, _ = load_selected_airports(route_codes_from_cache())
    titles = {code: a.wiki_title for code, a in chosen.items() if a.wiki_title}
    http = Http(min_interval=args.interval, max_tries=25, log=sys.stderr)
    if args.shard:
        i, n = (int(x) for x in args.shard.split("/"))
        print("wiki shard:", wiki_shard(http, titles, CACHE, i, n, Path(args.out)))
    else:
        print("wiki:", wiki_refresh(http, titles, CACHE))
    return 0


def cmd_wiki_merge(args) -> int:
    from .wikirefresh import wiki_merge

    shards = sorted(Path(args.shards).glob("*.json"))
    print("wiki merge:", wiki_merge(Http(min_interval=0.3, log=sys.stderr), CACHE, shards))
    return 0


def cmd_build(args) -> int:
    from .dataset import run_build

    if not (WORK / "airports.csv").exists():
        download_ourairports(Http(), WORK)
    return run_build(WORK, CACHE, ROOT / "pipeline" / "curated", ROOT / "web" / "data",
                     ROOT / "reports" / "qa-latest.md", force=args.force)


def index_rows():
    _, chosen, _ = load_selected_airports(route_codes_from_cache())
    return [(a.iata, a.lat, a.lon, a.elevation_ft or 0) for a in chosen.values()]


def cmd_adsb_day(args) -> int:
    import datetime as dt
    import time

    from .adsb.day import process_tar, write_legs
    from .adsb.stream import open_day

    day = dt.date.fromisoformat(args.date)
    t0 = time.time()
    stream, base = open_day(Http(min_interval=0, max_tries=6, log=sys.stderr), day)
    with stream:
        legs = process_tar(stream, index_rows(), workers=args.workers)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_legs(out, legs)
    full = sum(1 for leg in legs if leg.dep and leg.arr)
    print(f"{day}: {len(legs)} legs ({full} with both airports) from {base.rsplit('/', 1)[-1]} in {time.time() - t0:.0f}s")
    return 0


def cmd_aggregate(args) -> int:
    from .dataset import run_aggregate

    if not (WORK / "airports.csv").exists():
        download_ourairports(Http(), WORK)
    return run_aggregate(WORK, CACHE, ROOT / "pipeline" / "curated", Path(args.legs))


def cmd_dates(args) -> int:
    import datetime as dt

    from .adsb.dates import backfill_dates, latest_week

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    days = backfill_dates(today, args.backfill) if args.backfill else latest_week(today)
    print(json.dumps([d.isoformat() for d in days]))
    return 0


def cmd_world(args) -> int:
    from .world import build_world

    size = build_world(Http(), ROOT / "web" / "data" / "world.json")
    print(f"world.json: {size} bytes")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="routeatlas_pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("airports", help="download OurAirports CSVs").set_defaults(fn=cmd_airports)
    c = sub.add_parser("climate", help="fetch NASA POWER normals for new airports")
    c.add_argument("--interval", type=float, default=1.0)
    c.set_defaults(fn=cmd_climate)
    w = sub.add_parser("wiki", help="refresh Wikipedia destination tables and Wikidata codes")
    w.add_argument("--interval", type=float, default=1.0)
    w.add_argument("--shard", help="I/N: only this shard of the airport articles")
    w.add_argument("--out", help="shard output file (with --shard)")
    w.set_defaults(fn=cmd_wiki)
    wm = sub.add_parser("wiki-merge", help="merge wiki shard files into the caches and refresh Wikidata codes")
    wm.add_argument("--shards", required=True)
    wm.set_defaults(fn=cmd_wiki_merge)
    b = sub.add_parser("build", help="build web/data from the caches")
    b.add_argument("--force", action="store_true", help="write even if the QA gate fails")
    b.set_defaults(fn=cmd_build)
    d = sub.add_parser("adsb-day", help="extract flight legs from one day of the adsb.lol archive")
    d.add_argument("--date", required=True)
    d.add_argument("--out", required=True)
    d.add_argument("--workers", type=int, default=4)
    d.set_defaults(fn=cmd_adsb_day)
    g = sub.add_parser("aggregate", help="turn legs-*.csv.gz files into cache/schedules.json")
    g.add_argument("--legs", required=True)
    g.set_defaults(fn=cmd_aggregate)
    t = sub.add_parser("dates", help="print the archive days to process as JSON")
    t.add_argument("--latest", action="store_true", help="the most recent full week (default)")
    t.add_argument("--backfill", type=int, default=0, help="one week in each of the past N months")
    t.add_argument("--today")
    t.set_defaults(fn=cmd_dates)
    sub.add_parser("world", help="write web/data/world.json (country shapes)").set_defaults(fn=cmd_world)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
