"""Airports from OurAirports (public domain), plus time zones and metro groups."""
from __future__ import annotations

import csv
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import yaml

OURAIRPORTS = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/{name}.csv"
KINDS = {"large_airport": "large", "medium_airport": "medium", "small_airport": "small", "seaplane_base": "seaplane"}
KIND_RANK = {"large": 0, "medium": 1, "small": 2, "seaplane": 3}


@dataclass
class Airport:
    iata: str
    icao: str | None
    name: str
    city: str
    country: str
    continent: str
    lat: float
    lon: float
    elevation_ft: int | None
    kind: str
    scheduled: bool
    wiki_title: str | None
    tz: str | None = None
    metro: str | None = None


def download_ourairports(http, dest_dir) -> tuple[Path, Path]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for name in ("airports", "countries"):
        path = dest / f"{name}.csv"
        path.write_bytes(http.get_bytes(OURAIRPORTS.format(name=name)))
        out.append(path)
    return out[0], out[1]


def wiki_title_from_url(url: str | None) -> str | None:
    if not url or "en.wikipedia.org/wiki/" not in url:
        return None
    part = url.split("/wiki/", 1)[1].split("#", 1)[0]
    title = urllib.parse.unquote(part).replace("_", " ").strip()
    return title or None


def _int_or_none(s: str) -> int | None:
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def _better(a: Airport, b: Airport) -> bool:
    """True when a should win over b for the same IATA code."""
    return (not a.scheduled, KIND_RANK.get(a.kind, 9)) < (not b.scheduled, KIND_RANK.get(b.kind, 9))


def load_airports(airports_csv, countries_csv) -> tuple[dict[str, Airport], dict[str, dict]]:
    countries: dict[str, dict] = {}
    with open(countries_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            countries[row["code"]] = {"n": row["name"], "ct": row["continent"]}
    airports: dict[str, Airport] = {}
    with open(airports_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            iata = (row.get("iata_code") or "").strip().upper()
            kind = KINDS.get(row["type"])
            if len(iata) != 3 or not iata.isalpha() or kind is None:
                continue
            a = Airport(
                iata=iata,
                icao=(row.get("icao_code") or "").strip() or None,
                name=row["name"].strip(),
                city=(row.get("municipality") or "").strip(),
                country=row["iso_country"],
                continent=row["continent"],
                lat=float(row["latitude_deg"]),
                lon=float(row["longitude_deg"]),
                elevation_ft=_int_or_none(row.get("elevation_ft")),
                kind=kind,
                scheduled=row.get("scheduled_service") == "yes",
                wiki_title=wiki_title_from_url(row.get("wikipedia_link")),
            )
            if iata not in airports or _better(a, airports[iata]):
                airports[iata] = a
    return airports, countries


def select_airports(all_airports: dict[str, Airport], route_codes: set[str]) -> dict[str, Airport]:
    return {k: a for k, a in all_airports.items() if a.scheduled or k in route_codes}


def assign_timezones(airports: dict[str, Airport]) -> None:
    from timezonefinder import TimezoneFinder

    tf = TimezoneFinder()
    for a in airports.values():
        a.tz = tf.timezone_at(lng=a.lon, lat=a.lat) or tf.timezone_at_land(lng=a.lon, lat=a.lat)


def load_metros(path) -> dict[str, list[str]]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {code: list(v["airports"]) for code, v in data.items()}


def metro_names(path) -> dict[str, str]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {code: v["name"] for code, v in data.items()}
