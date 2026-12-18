import json

from routeatlas_pipeline.wikirefresh import wiki_refresh

TEXT = """==Airlines and destinations==
{{Airport destination list
| [[Example Air]] | [[Alpha Airport|Alpha]], [[Bravo redirect|Bravo]]
}}
"""
QIDS = {"Faro Airport": "Q1", "Alpha Airport": "Q2", "Bravo Airport": "Q3", "Example Air": "Q4"}


class FakeHttp:
    def __init__(self):
        self.calls = []

    def get_json(self, url, params=None):
        p = params or {}
        self.calls.append((url, p))
        if "wikidata" in url:
            ents = {q: {"claims": {"P238": [{"rank": "normal", "mainsnak": {"datavalue": {"value": "C" + q}}}]}}
                    for q in p["ids"].split("|")}
            return {"entities": ents}
        titles = p["titles"].split("|")
        if "content" in p.get("rvprop", ""):
            return {"query": {"pages": [{"title": t, "revisions": [{"revid": 1, "timestamp": "2026-12-01T00:00:00Z",
                                                                     "slots": {"main": {"content": TEXT}}}]} for t in titles]}}
        redirects = [{"from": "Bravo redirect", "to": "Bravo Airport"}] if "Bravo redirect" in titles else []
        pages = []
        for t in titles:
            canon = "Bravo Airport" if t == "Bravo redirect" else t
            pages.append({"title": canon, "revisions": [{"revid": 1, "timestamp": "2026-12-01T00:00:00Z"}],
                          "pageprops": {"wikibase_item": QIDS[canon]}})
        return {"query": {"redirects": redirects, "pages": pages}}


def test_wiki_refresh_writes_caches(tmp_path):
    http = FakeHttp()
    summary = wiki_refresh(http, {"FAO": "Faro Airport"}, tmp_path)
    rows = json.loads((tmp_path / "wiki_rows.json").read_text())
    links = json.loads((tmp_path / "wiki_links.json").read_text())
    wd = json.loads((tmp_path / "wikidata.json").read_text())
    assert rows["Faro Airport"]["rows"][0][:3] == ["Example Air", "Example Air", "Alpha Airport"]
    assert links["Bravo redirect"] == {"title": "Bravo Airport", "qid": "Q3"}
    assert links["Example Air"]["qid"] == "Q4"
    assert wd["Q2"]["iata"] == ["CQ2"] and wd["Q1"]["iata"] == ["CQ1"]
    assert summary["airport_pages"] == 1 and summary["errors"] == 0


def test_second_run_only_resolves_new_links(tmp_path):
    wiki_refresh(FakeHttp(), {"FAO": "Faro Airport"}, tmp_path)
    http = FakeHttp()
    wiki_refresh(http, {"FAO": "Faro Airport"}, tmp_path)
    link_calls = [p for url, p in http.calls if "wikipedia" in url and "Alpha Airport" in p.get("titles", "")]
    assert link_calls == []
