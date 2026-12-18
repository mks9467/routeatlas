from routeatlas_pipeline.http import HttpError
from routeatlas_pipeline.wikidata import lookup_qids
from routeatlas_pipeline.wikipedia import fetch_revisions, refresh_cache


class FakeHttp:
    def __init__(self, responder):
        self.responder = responder
        self.calls = []

    def get_json(self, url, params=None):
        self.calls.append(params or {})
        return self.responder(url, params or {})


def rev_page(title, revid, qid=None):
    p = {"title": title, "revisions": [{"revid": revid, "timestamp": "2026-12-01T10:00:00Z"}]}
    if qid:
        p["pageprops"] = {"wikibase_item": qid}
    return p


def simple_revisions(params, revid=1):
    titles = params["titles"].split("|")
    return {"query": {"pages": [rev_page(t, revid, "Q1") for t in titles]}}


def test_batches_of_50():
    http = FakeHttp(lambda url, p: simple_revisions(p))
    out = fetch_revisions(http, [f"Airport {i}" for i in range(120)])
    assert len(http.calls) == 3
    assert len(out) == 120
    assert all(len(c["titles"].split("|")) <= 50 for c in http.calls)


def test_redirects_mapped():
    def responder(url, p):
        return {"query": {
            "normalized": [{"from": "paris Charles de Gaulle Airport", "to": "Paris Charles de Gaulle Airport"}],
            "redirects": [{"from": "Paris Charles de Gaulle Airport", "to": "Charles de Gaulle Airport"}],
            "pages": [rev_page("Charles de Gaulle Airport", 5, "Q90")]}}
    out = fetch_revisions(FakeHttp(responder), ["paris Charles de Gaulle Airport"])
    assert out["paris Charles de Gaulle Airport"] == {
        "title": "Charles de Gaulle Airport", "revid": 5, "ts": "2026-12-01", "qid": "Q90"}


def test_missing_page_omitted():
    def responder(url, p):
        return {"query": {"pages": [{"title": "Nowhere Airport", "missing": True}, rev_page("Faro Airport", 3)]}}
    out = fetch_revisions(FakeHttp(responder), ["Nowhere Airport", "Faro Airport"])
    assert set(out) == {"Faro Airport"}


TEXT = """==Airlines and destinations==
{{Airport destination list
| [[Example Air]] | [[Alpha Airport|Alpha]]
}}
"""


def content_or_revisions(revid, fail_content=False):
    def responder(url, p):
        if "content" in p.get("rvprop", ""):
            if fail_content:
                raise HttpError(429, url)
            titles = p["titles"].split("|")
            return {"query": {"pages": [
                {"title": t, "revisions": [{"revid": revid, "timestamp": "2026-12-02T00:00:00Z",
                                            "slots": {"main": {"content": TEXT}}}]} for t in titles]}}
        return simple_revisions(p, revid)
    return responder


def test_unchanged_revid_not_refetched():
    cache = {"Faro Airport": {"revid": 7, "ts": "2026-11-01", "rows": [["X", "X", "Y", "Y", False, False, None, None, None]]}}
    http = FakeHttp(content_or_revisions(7))
    out = refresh_cache(http, cache, ["Faro Airport"])
    assert not any("content" in c.get("rvprop", "") for c in http.calls)
    assert out["Faro Airport"]["rows"] == cache["Faro Airport"]["rows"]
    assert out["_titles"]["Faro Airport"] == "Faro Airport"
    assert out["Faro Airport"]["qid"] == "Q1"


def test_changed_revid_refetched_and_parsed():
    cache = {"Faro Airport": {"revid": 7, "ts": "2026-11-01", "rows": []}}
    out = refresh_cache(FakeHttp(content_or_revisions(8)), cache, ["Faro Airport"])
    assert out["Faro Airport"]["revid"] == 8
    assert out["Faro Airport"]["qid"] == "Q1"
    assert out["Faro Airport"]["rows"] == [["Example Air", "Example Air", "Alpha Airport", "Alpha", False, False, None, None, None]]


def test_error_keeps_cache():
    rows = [["X", "X", "Y", "Y", False, False, None, None, None]]
    cache = {"Faro Airport": {"revid": 7, "ts": "2026-11-01", "rows": rows}}
    out = refresh_cache(FakeHttp(content_or_revisions(8, fail_content=True)), cache, ["Faro Airport"])
    assert out["Faro Airport"]["rows"] == rows
    assert out["Faro Airport"]["revid"] == 7
    assert out["_errors"] == ["Faro Airport"]


def test_revision_batch_error_keeps_going():
    def responder(url, p):
        if "Bad Airport" in p["titles"]:
            raise HttpError(503, url)
        return simple_revisions(p)
    titles = ["Bad Airport"] + [f"Airport {i}" for i in range(60)]
    out = fetch_revisions(FakeHttp(responder), titles)
    assert "Bad Airport" not in out and len(out) >= 10


def claim(value, rank="normal", end=False):
    c = {"rank": rank, "mainsnak": {"datavalue": {"value": value}}}
    if end:
        c["qualifiers"] = {"P582": [{}]}
    return c


def test_wikidata_codes():
    def responder(url, p):
        assert p["ids"] == "Q8691|Q9531"
        return {"entities": {
            "Q8691": {"claims": {"P238": [claim("LHR"), claim("LAP", rank="deprecated")],
                                 "P239": [claim("EGLL")]}},
            "Q9531": {"claims": {"P229": [claim("BA")], "P230": [claim("BAW")],
                                 "P856": [claim("https://www.britishairways.com", end=True),
                                          claim("https://www.britishairways.com/")]}}}}
    out = lookup_qids(FakeHttp(responder), ["Q9531", "Q8691", "Q8691"])
    assert out["Q8691"]["iata"] == ["LHR"] and out["Q8691"]["icao"] == ["EGLL"]
    assert out["Q9531"]["airline_iata"] == "BA" and out["Q9531"]["airline_icao"] == "BAW"
    assert out["Q9531"]["website"] == "https://www.britishairways.com/"


def test_refresh_checkpoints_every_10_batches():
    seen = []
    titles = [f"Airport {i}" for i in range(450)]  # 23 content batches of 20
    refresh_cache(FakeHttp(content_or_revisions(9)), {}, titles, checkpoint=lambda out: seen.append(len(out)))
    assert len(seen) == 2 and seen[0] >= 200
