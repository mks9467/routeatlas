import json
import shutil
from pathlib import Path

from routeatlas_pipeline.dataset import run_build

FIX = Path(__file__).parent / "fixtures"
CURATED = Path(__file__).parent.parent / "curated"


def row(airline, dest_link, dest_text, seasonal=False):
    return [airline, airline, dest_link, dest_text, seasonal, False, None, None, None]


def setup(tmp_path):
    work, cache, out = tmp_path / "work", tmp_path / "cache", tmp_path / "out"
    work.mkdir(), cache.mkdir()
    shutil.copy(FIX / "ourairports_airports.csv", work / "airports.csv")
    shutil.copy(FIX / "ourairports_countries.csv", work / "countries.csv")
    rows = {"Heathrow Airport": {"revid": 1, "ts": "2026-12-17", "qid": "Q8691",
                                 "rows": [row("British Airways", "John F. Kennedy International Airport", "New York–JFK"),
                                          row("British Airways", "Atlantis", "Atlantis")]},
            "John F. Kennedy International Airport": {"revid": 2, "ts": "2026-12-16", "qid": "Q8685",
                                                      "rows": [row("British Airways", "Heathrow Airport", "London–Heathrow"),
                                                               row("Delta Connection", "Gatwick Airport", "London–Gatwick", True)]},
            "_titles": {"Heathrow Airport": "Heathrow Airport",
                        "John F. Kennedy International Airport": "John F. Kennedy International Airport"}}
    links = {"British Airways": {"title": "British Airways", "qid": "Q9531"},
             "Delta Connection": {"title": "Delta Connection", "qid": "Q1"},
             "John F. Kennedy International Airport": {"title": "John F. Kennedy International Airport", "qid": "Q8685"},
             "Heathrow Airport": {"title": "Heathrow Airport", "qid": "Q8691"},
             "Gatwick Airport": {"title": "Gatwick Airport", "qid": "Q8703"}, "Atlantis": None}
    wd = {"Q9531": {"airline_iata": "BA", "airline_icao": "BAW", "website": None, "iata": [], "icao": []},
          "Q8685": {"iata": ["JFK"], "icao": ["KJFK"]}, "Q8691": {"iata": ["LHR"], "icao": ["EGLL"]},
          "Q8703": {"iata": ["LGW"], "icao": ["EGKK"]}}
    for name, data in (("wiki_rows.json", rows), ("wiki_links.json", links), ("wikidata.json", wd),
                       ("climate.json", {"LHR": {"g": 25.0, "t": [10.0] * 12, "r": [6.0] * 12, "p": [2.0] * 12, "c": [70.0] * 12},
                                         "LGW": [[0, 0, 0, 0]] * 12})):
        (cache / name).write_text(json.dumps(data))
    return work, cache, out


def test_run_build_writes_contract(tmp_path):
    work, cache, out = setup(tmp_path)
    code = run_build(work, cache, CURATED, out, tmp_path / "qa.md")
    assert code == 0
    routes = json.loads((out / "routes.json").read_text())
    pairs = {(r["a"], r["b"]): {s["al"] for s in r["s"]} for r in routes}
    assert pairs == {("JFK", "LHR"): {"BA"}, ("JFK", "LGW"): {"DL+"}}
    airports = {a["i"]: a for a in json.loads((out / "airports.json").read_text())}
    assert set(airports) == {"JFK", "LHR", "LGW"}
    assert airports["LHR"]["tz"] == "Europe/London" and airports["LHR"]["we"] == "2026-12-17"
    assert airports["LHR"]["g"] == "LON"
    metros = json.loads((out / "metros.json").read_text())
    assert metros["LON"]["a"] == ["LGW", "LHR"] and metros["LON"]["n"] == "London"
    report = (tmp_path / "qa.md").read_text()
    assert "Atlantis" in report and "Result: OK" in report
    assert json.loads((cache / "route_codes.json").read_text()) == ["JFK", "LGW", "LHR"]
    clim = json.loads((out / "climate.json").read_text())
    assert len(clim["LHR"]) == 48 and clim["LHR"][:4] == [13.0, 7.0, 62, 70]
    assert "LGW" not in clim   # entries in the old cache format are ignored until refetched
    meta = json.loads((out / "meta.json").read_text())
    assert meta["sources"]["Wikipedia"]["license"] == "CC BY-SA 4.0"


def test_run_build_blocks_shrink_and_keeps_old_data(tmp_path):
    work, cache, out = setup(tmp_path)
    assert run_build(work, cache, CURATED, out, tmp_path / "qa.md") == 0
    big = [{"a": f"A{i:03d}", "b": "LHR", "d": 1, "t": [1, 1], "to": [0, 0], "s": [{"al": "BA", "f": 0}]} for i in range(50)]
    (out / "routes.json").write_text(json.dumps(big))
    before = (out / "routes.json").read_text()
    assert run_build(work, cache, CURATED, out, tmp_path / "qa.md") == 2
    assert (out / "routes.json").read_text() == before
    assert "BLOCKED" in (tmp_path / "qa.md").read_text()
    assert run_build(work, cache, CURATED, out, tmp_path / "qa.md", force=True) == 0


def test_run_aggregate_then_build(tmp_path):
    import datetime as dt

    from routeatlas_pipeline.adsb.day import write_legs
    from routeatlas_pipeline.adsb.legs import Leg
    from routeatlas_pipeline.dataset import run_aggregate

    work, cache, out = setup(tmp_path)
    legs_dir = tmp_path / "legs"
    legs_dir.mkdir()
    t = dt.datetime(2026, 12, 9, 1, 30, tzinfo=dt.timezone.utc).timestamp()   # Tue 8 Dec, 20:15 New York gate time
    write_legs(legs_dir / "legs-2026-12-09.csv.gz",
               [Leg("400abc", "BAW178", "BAW", "178", "JFK", "LHR", t, t + 390 * 60, "B772", None, False, False)])
    assert run_aggregate(work, cache, CURATED, legs_dir) == 0
    blob = json.loads((cache / "schedules.json").read_text())
    assert blob["schedules"]["JFK"]["LHR"]["BA"]["g"][11] == 1 << 1
    assert blob["info"] == {"from": "2026-12-09", "to": "2026-12-09", "weeks": 1, "months": [12], "days": 1}
    assert run_build(work, cache, CURATED, out, tmp_path / "qa.md") == 0
    routes = json.loads((out / "routes.json").read_text())
    jfk = [r for r in routes if (r["a"], r["b"]) == ("JFK", "LHR")][0]
    assert jfk["to"] == [1, 0] and jfk["t"][0] == 410
    assert json.loads((out / "meta.json").read_text())["counts"]["scheduled_routes"] == 1
