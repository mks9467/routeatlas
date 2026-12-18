from pathlib import Path

from routeatlas_pipeline.airlines import build_airlines, color_for, load_curated

CURATED = load_curated(Path(__file__).parent.parent / "curated")
LINKS = {"British Airways": {"title": "British Airways", "qid": "Q9531"},
         "Delta Connection": {"title": "Delta Connection", "qid": "Q1186390"},
         "ITA Airways": {"title": "ITA Airways", "qid": "Q1"},
         "Asiana Airlines": {"title": "Asiana Airlines", "qid": "Q2"},
         "Hawaiian Airlines": {"title": "Hawaiian Airlines", "qid": "Q3"},
         "Delta Air Lines": {"title": "Delta Air Lines", "qid": "Q4"},
         "Ryanair": {"title": "Ryanair", "qid": "Q5"},
         "Old Air": {"title": "Old Air (airline)", "qid": "Q6"}}
WD = {"Q9531": {"airline_iata": "BA", "airline_icao": "BAW", "website": "https://www.britishairways.com/"},
      "Q1": {"airline_iata": "AZ", "airline_icao": "ITY"}, "Q2": {"airline_iata": "OZ", "airline_icao": "AAR"},
      "Q3": {"airline_iata": "HA", "airline_icao": "HAL"}, "Q4": {"airline_iata": "DL", "airline_icao": "DAL"},
      "Q5": {"airline_iata": "FR", "airline_icao": "RYR"}, "Q6": {"airline_iata": None, "airline_icao": "OLD"}}
REFS = [(k, k) for k in LINKS] + [(None, "Alaska Seaplanes")]


def build():
    return build_airlines(REFS, LINKS, WD, CURATED)


def test_codes_and_website():
    airlines, resolve = build()
    assert resolve("British Airways", "British Airways") == "BA"
    ba = airlines["BA"]
    assert ba.icao == "BAW" and ba.alliance == "oneworld" and ba.website == "https://www.britishairways.com/"
    assert ba.name == "British Airways" and ba.lowcost is False


def test_brand_resolution():
    airlines, resolve = build()
    assert resolve("Delta Connection", "Delta Connection") == "DL+"
    dc = airlines["DL+"]
    assert dc.parent == "DL" and dc.alliance == "skyteam" and dc.name == "Delta Connection"


def test_alliance_2026():
    airlines, _ = build()
    assert airlines["AZ"].alliance == "star"
    assert airlines["OZ"].alliance is None
    assert airlines["HA"].alliance == "oneworld"


def test_lowcost_and_fallback_ids():
    airlines, resolve = build()
    assert airlines["FR"].lowcost is True
    assert resolve("Old Air", "Old Air") == "~OLD"
    assert airlines["~OLD"].name == "Old Air"
    sea = resolve(None, "Alaska Seaplanes")
    assert sea == "~ALASKA-SEAPLANES" and airlines[sea].iata is None


def test_color_is_deterministic_hex():
    assert color_for("BA") == color_for("BA")
    assert len(color_for("BA")) == 7 and color_for("BA").startswith("#")


def test_only_web_urls_kept_as_websites():
    links = {"Bad Air": {"title": "Bad Air", "qid": "Q7"}, "Old Web Air": {"title": "Old Web Air", "qid": "Q8"}}
    wd = {"Q7": {"airline_iata": "ZZ", "airline_icao": "ZZZ", "website": "javascript:alert(1)"},
          "Q8": {"airline_iata": "YY", "airline_icao": "YYY", "website": "http://example.org/"}}
    airlines, _ = build_airlines([("Bad Air", "Bad Air"), ("Old Web Air", "Old Web Air")], links, wd, CURATED)
    assert airlines["ZZ"].website is None
    assert airlines["YY"].website == "http://example.org/"


def test_airline_link_to_non_airline_entity_does_not_crash():
    links = {"Some Airport": {"title": "Some Airport", "qid": "Q9"}}
    wd = {"Q9": {"iata": ["SAP"], "icao": ["XSAP"], "airline_iata": None, "airline_icao": None, "website": None}}
    airlines, resolve = build_airlines([("Some Airport", "Some Airport")], links, wd, CURATED)
    aid = resolve("Some Airport", "Some Airport")
    assert aid == "~SOME-AIRPORT" and airlines[aid].iata is None and airlines[aid].icao is None
