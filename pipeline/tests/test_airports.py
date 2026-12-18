from pathlib import Path

from routeatlas_pipeline.airports import Airport, assign_timezones, load_airports, load_metros, select_airports

FIX = Path(__file__).parent / "fixtures"
CURATED = Path(__file__).parent.parent / "curated"


def _load():
    return load_airports(FIX / "ourairports_airports.csv", FIX / "ourairports_countries.csv")


def test_load_and_select():
    all_airports, countries = _load()
    chosen = select_airports(all_airports, route_codes={"SMA"})
    assert {"LHR", "SMA"} <= set(chosen)
    assert not {"XXH", "CLS"} & set(chosen)
    lhr = chosen["LHR"]
    assert lhr.wiki_title == "Heathrow Airport"
    assert lhr.icao == "EGLL" and lhr.country == "GB" and lhr.continent == "EU"
    assert lhr.elevation_ft == 83 and lhr.kind == "large" and lhr.scheduled
    assert countries["GB"]["n"] == "United Kingdom"


def test_unscheduled_without_routes_dropped():
    all_airports, _ = _load()
    assert "SMA" not in select_airports(all_airports, route_codes=set())


def test_iata_from_iata_column_only():
    all_airports, _ = _load()
    # the Mexican field has SMA only as a local code; the Azores airport owns the IATA code
    assert all_airports["SMA"].country == "PT"
    assert all_airports["SMA"].wiki_title == "Santa Maria Airport (Azores)"


def test_timezones():
    all_airports, _ = _load()
    chosen = {k: all_airports[k] for k in ("LHR", "JFK")}
    assign_timezones(chosen)
    assert chosen["LHR"].tz == "Europe/London"
    assert chosen["JFK"].tz == "America/New_York"


def test_metro():
    metros = load_metros(CURATED / "metros.yaml")
    assert {"LHR", "LGW"} <= set(metros["LON"])
    assert {"DXB", "DWC"} <= set(metros["DXB"])


def test_airport_is_dataclass():
    a = Airport("AAA", None, "A", "City", "GB", "EU", 1.0, 2.0, 0, "small", True, None)
    assert a.tz is None and a.metro is None
