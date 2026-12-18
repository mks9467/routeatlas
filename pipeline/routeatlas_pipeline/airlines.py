"""Airline table: codes from Wikidata, curated alliances, low-cost flags and regional brands."""
from __future__ import annotations

import colorsys
import re
import zlib
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Airline:
    id: str
    name: str
    iata: str | None
    icao: str | None
    country: str | None
    alliance: str | None
    lowcost: bool
    website: str | None
    wiki_title: str | None
    color: str
    parent: str | None


def load_curated(curated_dir) -> dict:
    d = Path(curated_dir)
    al = yaml.safe_load((d / "alliances.yaml").read_text(encoding="utf-8"))
    over = yaml.safe_load((d / "overrides.yaml").read_text(encoding="utf-8")) or {}
    return {
        "alliance": {code: name for name, codes in al.items() for code in codes},
        "lowcost": set(yaml.safe_load((d / "lowcost.yaml").read_text(encoding="utf-8"))["lowcost"]),
        "brands": over.get("brands") or {},
        "airport_titles": over.get("airport_titles") or {},
        "airlines": over.get("airlines") or {},
        "operators": yaml.safe_load((d / "operators.yaml").read_text(encoding="utf-8")) or {},
    }


def color_for(key: str) -> str:
    h = zlib.crc32(key.encode()) % 360 / 360.0
    s = 0.55 + (zlib.crc32(key.encode() + b"s") % 16) / 100.0
    lgt = 0.45 + (zlib.crc32(key.encode() + b"l") % 11) / 100.0
    r, g, b = colorsys.hls_to_rgb(h, lgt, s)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def display_name(title: str) -> str:
    return re.sub(r"\s*\((?:[^)]*\b(?:airline|airlines|brand|company)\b[^)]*)\)\s*$", "", title, flags=re.I).strip()


def slug(s: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", s.upper()).strip("-")


def build_airlines(refs, links: dict, wd: dict, curated: dict):
    """refs: iterable of (airline_link | None, airline_text). Returns (airlines by id, resolver)."""
    airlines: dict[str, Airline] = {}
    owner: dict[str, str] = {}   # id -> canonical key that claimed it
    memo: dict[tuple, str | None] = {}

    def make(link, text):
        info = links.get(link) or {} if link else {}
        canon = (info.get("title") or link) if link else None
        key = canon or f"text:{text}"
        brand = curated["brands"].get(canon or "") or curated["brands"].get(link or "")
        if brand:
            aid, parent, name, iata, icao, web = brand["id"], brand["parent"], brand["name"], None, None, None
        else:
            codes = dict(wd.get(info.get("qid")) or {})
            codes.update(curated["airlines"].get(canon or "", {}))
            iata, icao = codes.get("airline_iata") or codes.get("iata"), codes.get("airline_icao") or codes.get("icao")
            web, parent = codes.get("website"), None
            if not (isinstance(web, str) and re.match(r"^https?://[^\s<>\"']+$", web)):
                web = None
            name = codes.get("name") or (display_name(canon) if canon else text.strip())
            if iata and owner.get(iata, key) == key:
                aid = iata
            elif icao and owner.get("~" + icao, key) == key:
                aid = "~" + icao
            else:
                aid = "~" + slug(name)
        if not name:
            return None
        owner.setdefault(aid, key)
        if aid not in airlines:
            alliance_code = parent or iata
            airlines[aid] = Airline(
                id=aid, name=name, iata=iata, icao=icao, country=None,
                alliance=curated["alliance"].get(alliance_code or ""),
                lowcost=(iata or "") in curated["lowcost"], website=web, wiki_title=canon,
                color=color_for(aid), parent=parent)
        return aid

    def resolve(link, text):
        k = (link, text if not link else None)
        if k not in memo:
            memo[k] = make(link, text)
        return memo[k]

    for link, text in refs:
        resolve(link, text)
    return airlines, resolve
