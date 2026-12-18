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
