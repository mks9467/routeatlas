"""Fetch airport articles from English Wikipedia, re-downloading only articles that changed."""
from __future__ import annotations

import sys
from dataclasses import astuple

from .http import HttpError
from .wikitables import parse_destinations

API = "https://en.wikipedia.org/w/api.php"


def _chunks(xs: list, n: int):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def fetch_revisions(http, titles, log=sys.stderr) -> dict[str, dict]:
    """requested title -> {"title": canonical, "revid", "ts": YYYY-MM-DD, "qid"}; missing pages omitted."""
    out: dict[str, dict] = {}
    for n, batch in enumerate(_chunks(sorted(set(titles)), 50), 1):
        if n % 10 == 0:
            print(f"revisions batch {n}", file=log, flush=True)
        try:
            d = http.get_json(API, {
                "action": "query", "prop": "revisions|pageprops", "rvprop": "ids|timestamp",
                "ppprop": "wikibase_item", "titles": "|".join(batch), "redirects": "1",
                "format": "json", "formatversion": "2"})
        except HttpError as e:
            print(f"revisions batch failed ({e}); skipped {len(batch)} titles", file=log)
            continue
        q = d.get("query", {})
        steps = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redirects = {r["from"]: r["to"] for r in q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", []) if not p.get("missing") and p.get("revisions")}
        for req in batch:
            canon = steps.get(req, req)
            seen = set()
            while canon in redirects and canon not in seen:
                seen.add(canon)
                canon = redirects[canon]
            p = pages.get(canon)
            if p:
                rev = p["revisions"][0]
                out[req] = {"title": canon, "revid": rev["revid"], "ts": rev["timestamp"][:10],
                            "qid": p.get("pageprops", {}).get("wikibase_item")}
    return out


def fetch_wikitext(http, titles, batch_size: int = 20) -> dict[str, str]:
    """canonical title -> wikitext. Raises HttpError when a batch fails."""
    out: dict[str, str] = {}
    for batch in _chunks(list(titles), batch_size):
        d = http.get_json(API, {
            "action": "query", "prop": "revisions", "rvprop": "content|ids", "rvslots": "main",
            "titles": "|".join(batch), "redirects": "1", "format": "json", "formatversion": "2"})
        for p in d.get("query", {}).get("pages", []):
            revs = p.get("revisions") or []
            if revs and "slots" in revs[0]:
                out[p["title"]] = revs[0]["slots"]["main"].get("content", "")
    return out


def refresh_cache(http, cache: dict, titles, log=sys.stderr, checkpoint=None) -> dict:
    """Update {canonical: {"revid","ts","rows"}} for the given titles; keep cached rows on errors."""
    out = {k: v for k, v in cache.items() if not k.startswith("_")}
    title_map = dict(cache.get("_titles", {}))
    errors: list[str] = []
    revs = fetch_revisions(http, titles, log=log)
    changed: dict[str, dict] = {}
    for req, info in revs.items():
        title_map[req] = info["title"]
        cached = out.get(info["title"])
        if not cached or cached.get("revid") != info["revid"]:
            changed[info["title"]] = info
        else:
            cached["qid"] = info.get("qid")
    todo = sorted(changed)
    for n, batch in enumerate(_chunks(todo, 20), 1):
        try:
            texts = fetch_wikitext(http, batch)
        except HttpError as e:
            print(f"wikitext batch failed ({e})", file=log)
            errors.extend(batch)
            continue
        for title in batch:
            if title not in texts:
                errors.append(title)
                continue
            info = changed[title]
            out[title] = {"revid": info["revid"], "ts": info["ts"], "qid": info.get("qid"),
                          "rows": [list(astuple(r)) for r in parse_destinations(texts[title])]}
        if n % 10 == 0:
            print(f"wikitext {min(n * 20, len(todo))}/{len(todo)}", file=log, flush=True)
            if checkpoint:
                checkpoint({**out, "_titles": title_map})
    out["_titles"] = title_map
    if errors:
        out["_errors"] = errors
    return out
