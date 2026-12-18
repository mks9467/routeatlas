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
    from .wikirefresh import wiki_refresh

    _, chosen, _ = load_selected_airports(route_codes_from_cache())
    titles = {code: a.wiki_title for code, a in chosen.items() if a.wiki_title}
    summary = wiki_refresh(Http(min_interval=args.interval, max_tries=25, log=sys.stderr), titles, CACHE)
    print("wiki:", summary)
    return 0


def cmd_build(args) -> int:
    from .dataset import run_build

    if not (WORK / "airports.csv").exists():
        download_ourairports(Http(), WORK)
    return run_build(WORK, CACHE, ROOT / "pipeline" / "curated", ROOT / "web" / "data",
                     ROOT / "reports" / "qa-latest.md", force=args.force)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="routeatlas_pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("airports", help="download OurAirports CSVs").set_defaults(fn=cmd_airports)
    c = sub.add_parser("climate", help="fetch NASA POWER normals for new airports")
    c.add_argument("--interval", type=float, default=1.0)
    c.set_defaults(fn=cmd_climate)
    w = sub.add_parser("wiki", help="refresh Wikipedia destination tables and Wikidata codes")
    w.add_argument("--interval", type=float, default=1.0)
    w.set_defaults(fn=cmd_wiki)
    b = sub.add_parser("build", help="build web/data from the caches")
    b.add_argument("--force", action="store_true", help="write even if the QA gate fails")
    b.set_defaults(fn=cmd_build)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
