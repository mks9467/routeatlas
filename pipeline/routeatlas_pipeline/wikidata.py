"""Airport and airline codes from Wikidata (CC0)."""
from __future__ import annotations

import sys

from .http import HttpError

API = "https://www.wikidata.org/w/api.php"


def _values(claims: dict, prop: str) -> list:
    stmts = [c for c in claims.get(prop, []) if c.get("rank") != "deprecated" and "P582" not in c.get("qualifiers", {})]
    stmts.sort(key=lambda c: 0 if c.get("rank") == "preferred" else 1)
    out = []
    for c in stmts:
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, str) and v not in out:
            out.append(v)
    return out


def lookup_qids(http, qids, log=sys.stderr) -> dict[str, dict]:
    out: dict[str, dict] = {}
    ids = sorted({q for q in qids if q})
    for i in range(0, len(ids), 50):
        batch = ids[i:i + 50]
        try:
            d = http.get_json(API, {"action": "wbgetentities", "ids": "|".join(batch),
                                    "props": "claims", "format": "json"})
        except HttpError as e:
            print(f"wikidata batch failed ({e})", file=log)
            continue
        for qid, ent in d.get("entities", {}).items():
            claims = ent.get("claims", {})
            ai, ac, web = _values(claims, "P229"), _values(claims, "P230"), _values(claims, "P856")
            out[qid] = {"iata": _values(claims, "P238"), "icao": _values(claims, "P239"),
                        "airline_iata": ai[0] if ai else None, "airline_icao": ac[0] if ac else None,
                        "website": web[0] if web else None}
    return out
