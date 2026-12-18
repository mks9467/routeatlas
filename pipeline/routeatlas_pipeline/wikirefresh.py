"""The full Wikipedia + Wikidata refresh: airport pages, link resolution, codes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .wikidata import lookup_qids
from .wikipedia import fetch_revisions, refresh_cache


def _read(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def wiki_refresh(http, titles_by_iata: dict[str, str], cache_dir, log=sys.stderr) -> dict:
    cache_dir = Path(cache_dir)
    rows_path, links_path, wd_path = (cache_dir / n for n in ("wiki_rows.json", "wiki_links.json", "wikidata.json"))

    rows = refresh_cache(http, _read(rows_path, {}), sorted(set(titles_by_iata.values())), log=log,
                         checkpoint=lambda partial: _write(rows_path, partial))
    _write(rows_path, rows)

    links = _read(links_path, {})
    wanted = set()
    for key, entry in rows.items():
        if key.startswith("_"):
            continue
        for r in entry["rows"]:
            wanted.update(t for t in (r[0], r[2]) if t)
    new = sorted(t for t in wanted if links.get(t) is None)
    resolved = fetch_revisions(http, new, log=log) if new else {}
    for t in new:
        info = resolved.get(t)
        links[t] = {"title": info["title"], "qid": info["qid"]} if info else None
    _write(links_path, links)

    qids = {v["qid"] for v in links.values() if v and v.get("qid")}
    qids |= {e.get("qid") for k, e in rows.items() if not k.startswith("_") and e.get("qid")}
    wd = _read(wd_path, {})
    wd.update(lookup_qids(http, sorted(qids), log=log))
    _write(wd_path, wd)
    return {"airport_pages": len([k for k in rows if not k.startswith("_")]),
            "links": len(links), "unresolved_links": sum(1 for v in links.values() if v is None),
            "qids": len(qids), "errors": len(rows.get("_errors", []))}


def shard_titles(titles, i: int, n: int) -> list[str]:
    import zlib

    return sorted(t for t in set(titles) if zlib.crc32(t.encode()) % n == i)


def wiki_shard(http, titles_by_iata: dict[str, str], cache_dir, i: int, n: int, out_path, log=sys.stderr) -> dict:
    """Refresh one shard of the airport articles and resolve the links they contain; write a shard blob."""
    cache_dir, out_path = Path(cache_dir), Path(out_path)
    mine = shard_titles(titles_by_iata.values(), i, n)
    full = _read(cache_dir / "wiki_rows.json", {})
    known = full.get("_titles", {})
    subset = {"_titles": {t: known[t] for t in mine if t in known}}
    for t in mine:
        canon = known.get(t, t)
        if canon in full:
            subset[canon] = full[canon]
    links_cache = _read(cache_dir / "wiki_links.json", {})
    rows = refresh_cache(http, subset, mine, log=log,
                         checkpoint=lambda partial: _write(out_path, {"rows": partial, "links": {}}))
    wanted = set()
    for key, entry in rows.items():
        if not key.startswith("_"):
            for r in entry["rows"]:
                wanted.update(t for t in (r[0], r[2]) if t)
    new = sorted(t for t in wanted if links_cache.get(t) is None)
    resolved = fetch_revisions(http, new, log=log) if new else {}
    links = {t: ({"title": resolved[t]["title"], "qid": resolved[t]["qid"]} if t in resolved else None) for t in new}
    _write(out_path, {"rows": rows, "links": links})
    return {"titles": len(mine), "errors": len(rows.get("_errors", [])), "new_links": len(new)}


def merge_shards(cache_rows: dict, cache_links: dict, blobs: list[dict]) -> tuple[dict, dict]:
    rows = {k: v for k, v in cache_rows.items() if k != "_errors"}
    rows["_titles"] = dict(cache_rows.get("_titles", {}))
    errors: list[str] = []
    links = dict(cache_links)
    for blob in blobs:
        for k, v in blob.get("rows", {}).items():
            if k == "_titles":
                rows["_titles"].update(v)
            elif k == "_errors":
                errors.extend(v)
            else:
                rows[k] = v
        for k, v in blob.get("links", {}).items():
            if v is not None or k not in links:
                links[k] = v
    if errors:
        rows["_errors"] = sorted(set(errors))
    return rows, links


def wiki_merge(http, cache_dir, shard_paths, log=sys.stderr) -> dict:
    cache_dir = Path(cache_dir)
    rows_path, links_path, wd_path = (cache_dir / n for n in ("wiki_rows.json", "wiki_links.json", "wikidata.json"))
    blobs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in shard_paths]
    rows, links = merge_shards(_read(rows_path, {}), _read(links_path, {}), blobs)
    _write(rows_path, rows)
    _write(links_path, links)
    qids = {v["qid"] for v in links.values() if v and v.get("qid")}
    qids |= {e.get("qid") for k, e in rows.items() if not k.startswith("_") and e.get("qid")}
    wd = _read(wd_path, {})
    wd.update(lookup_qids(http, sorted(qids), log=log))
    _write(wd_path, wd)
    return {"airport_pages": len([k for k in rows if not k.startswith("_")]), "links": len(links),
            "unresolved_links": sum(1 for v in links.values() if v is None), "qids": len(qids),
            "errors": len(rows.get("_errors", [])), "shards": len(blobs)}
