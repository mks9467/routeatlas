import json

from routeatlas_pipeline.wikirefresh import merge_shards, shard_titles, wiki_merge, wiki_shard
from tests.test_wikirefresh import FakeHttp


def test_shard_titles_partition():
    titles = [f"Airport {i}" for i in range(200)]
    shards = [shard_titles(titles, i, 8) for i in range(8)]
    assert sorted(t for s in shards for t in s) == sorted(titles)
    assert all(len(s) > 5 for s in shards)
    assert shard_titles(titles, 3, 8) == shard_titles(list(reversed(titles)), 3, 8)


def test_merge_shards():
    cache_rows = {"A": {"revid": 1, "rows": [], "ts": "x"}, "_titles": {"a": "A"}, "_errors": ["old"]}
    links = {"L1": {"title": "L1", "qid": "Q1"}}
    blobs = [{"rows": {"B": {"revid": 2, "rows": [], "ts": "y"}, "_titles": {"b": "B"}, "_errors": ["C"]},
              "links": {"L2": {"title": "L2", "qid": "Q2"}}},
             {"rows": {"A": {"revid": 3, "rows": [], "ts": "z"}, "_titles": {"a": "A"}}, "links": {"L1": None}}]
    rows, merged = merge_shards(cache_rows, links, blobs)
    assert rows["A"]["revid"] == 3 and rows["B"]["revid"] == 2
    assert rows["_titles"] == {"a": "A", "b": "B"} and rows["_errors"] == ["C"]
    assert merged["L1"] == {"title": "L1", "qid": "Q1"}   # a failed re-resolution does not erase a known link
    assert merged["L2"]["qid"] == "Q2"


def test_shard_then_merge(tmp_path):
    out = tmp_path / "shards"
    out.mkdir()
    wiki_shard(FakeHttp(), {"FAO": "Faro Airport"}, tmp_path, 0, 1, out / "s0.json")
    blob = json.loads((out / "s0.json").read_text())
    assert "Faro Airport" in blob["rows"]
    assert blob["links"]["Bravo redirect"] == {"title": "Bravo Airport", "qid": "Q3"}
    summary = wiki_merge(FakeHttp(), tmp_path, sorted(out.glob("*.json")))
    wd = json.loads((tmp_path / "wikidata.json").read_text())
    assert wd["Q1"]["iata"] == ["CQ1"] and wd["Q3"]["iata"] == ["CQ3"]
    assert summary["airport_pages"] == 1
    assert json.loads((tmp_path / "wiki_rows.json").read_text())["Faro Airport"]["rows"]
