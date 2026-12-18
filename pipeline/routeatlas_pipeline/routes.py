"""Merge per-airport destination rows into undirected routes with per-airline details."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

SEASONAL, CHARTER, OBSERVED_ONLY, NOT_SEEN, ONE_SIDED = 1, 2, 4, 8, 16


@dataclass
class CarrierInfo:
    flags: int = 0
    begins: str | None = None
    ends: str | None = None
    resumes: str | None = None
    sides: set = field(default_factory=set)
    _charter_sides: set = field(default_factory=set)


@dataclass
class Route:
    a: str
    b: str
    carriers: dict = field(default_factory=dict)


def make_airport_resolver(links: dict, wd: dict, title_to_iata: dict, valid: set,
                          overrides: dict | None = None) -> Callable[[str | None, str], str | None]:
    """Map a destination link to an IATA code: override, OurAirports title, then Wikidata codes."""
    overrides = overrides or {}
    cache: dict = {}

    def resolve(link, text):
        if not link:
            return None
        if link in cache:
            return cache[link]
        info = links.get(link) or {}
        canon = info.get("title") or link
        code = overrides.get(link) or overrides.get(canon) or title_to_iata.get(canon) or title_to_iata.get(link)
        if not code:
            for c in (wd.get(info.get("qid")) or {}).get("iata", []):
                if c in valid:
                    code = c
                    break
        cache[link] = code if code in valid else None
        return cache[link]

    return resolve


def merge_routes(rows_by_airport: dict, resolve_airport, resolve_airline, fetched: set | None = None):
    fetched = set(rows_by_airport) if fetched is None else fetched
    routes: dict[tuple[str, str], Route] = {}
    unresolved: list[dict] = []
    for origin, rows in sorted(rows_by_airport.items()):
        for r in rows:
            dest = resolve_airport(r.dest_link, r.dest_text)
            if not dest:
                unresolved.append({"airport": origin, "airline": r.airline_text, "dest": r.dest_link or r.dest_text,
                                   "reason": "destination"})
                continue
            al = resolve_airline(r.airline_link, r.airline_text)
            if not al:
                unresolved.append({"airport": origin, "airline": r.airline_text, "dest": r.dest_link or r.dest_text,
                                   "reason": "airline"})
                continue
            if dest == origin:
                continue
            a, b = sorted((origin, dest))
            ci = routes.setdefault((a, b), Route(a, b)).carriers.setdefault(al, CarrierInfo())
            ci.sides.add(origin)
            if r.seasonal:
                ci.flags |= SEASONAL
            if r.charter:
                ci._charter_sides.add(origin)
            ci.begins = ci.begins or r.begins
            ci.ends = ci.ends or r.ends
            ci.resumes = ci.resumes or r.resumes
    for (a, b), route in routes.items():
        for ci in route.carriers.values():
            if ci._charter_sides and ci._charter_sides == ci.sides:
                ci.flags |= CHARTER
            if len(ci.sides) == 1 and {a, b} <= fetched:
                ci.flags |= ONE_SIDED
    return dict(sorted(routes.items())), unresolved
