from routeatlas_pipeline.routes import (CHARTER, ONE_SIDED, SEASONAL, make_airport_resolver, merge_routes)
from routeatlas_pipeline.wikitables import DestRow


def row(airline, dest, seasonal=False, charter=False, begins=None, ends=None):
    return DestRow(airline, airline, dest, dest, seasonal, charter, begins, ends, None)


AIRPORTS = {"LHR Page": "LHR", "JFK Page": "JFK", "DXB Page": "DXB"}


def res_airport(link, text):
    return AIRPORTS.get(link)


def res_airline(link, text):
    return {"BA": "BA", "EK": "EK", "AA": "AA"}.get(link)


def test_both_sides_merge():
    routes, unresolved = merge_routes({"LHR": [row("BA", "JFK Page")], "JFK": [row("BA", "LHR Page")]},
                                      res_airport, res_airline, fetched={"LHR", "JFK"})
    assert list(routes) == [("JFK", "LHR")]
    ci = routes[("JFK", "LHR")].carriers["BA"]
    assert ci.sides == {"LHR", "JFK"} and ci.flags & ONE_SIDED == 0
    assert unresolved == []


def test_one_sided_flag():
    routes, _ = merge_routes({"LHR": [row("AA", "JFK Page")], "JFK": []}, res_airport, res_airline,
                             fetched={"LHR", "JFK"})
    assert routes[("JFK", "LHR")].carriers["AA"].flags & ONE_SIDED


def test_one_sided_not_flagged_when_other_page_missing():
    routes, _ = merge_routes({"LHR": [row("AA", "JFK Page")]}, res_airport, res_airline, fetched={"LHR"})
    assert routes[("JFK", "LHR")].carriers["AA"].flags & ONE_SIDED == 0


def test_seasonal_if_either_side():
    routes, _ = merge_routes({"LHR": [row("BA", "JFK Page", seasonal=True)], "JFK": [row("BA", "LHR Page")]},
                             res_airport, res_airline, fetched={"LHR", "JFK"})
    assert routes[("JFK", "LHR")].carriers["BA"].flags & SEASONAL


def test_charter_only_if_every_side_says_charter():
    routes, _ = merge_routes({"LHR": [row("BA", "JFK Page", charter=True)], "JFK": [row("BA", "LHR Page")]},
                             res_airport, res_airline, fetched={"LHR", "JFK"})
    assert routes[("JFK", "LHR")].carriers["BA"].flags & CHARTER == 0
    routes, _ = merge_routes({"LHR": [row("BA", "JFK Page", charter=True)]}, res_airport, res_airline, fetched={"LHR"})
    assert routes[("JFK", "LHR")].carriers["BA"].flags & CHARTER


def test_dates_kept():
    routes, _ = merge_routes({"DXB": [row("EK", "JFK Page", begins="2027-03-29")], "JFK": [row("EK", "DXB Page")]},
                             res_airport, res_airline, fetched={"DXB", "JFK"})
    assert routes[("DXB", "JFK")].carriers["EK"].begins == "2027-03-29"


def test_unresolved_reported():
    routes, unresolved = merge_routes({"LHR": [row("BA", "Atlantis City"), row("ZZ", "JFK Page")]},
                                      res_airport, res_airline, fetched={"LHR"})
    assert routes == {}
    assert {"airport": "LHR", "airline": "BA", "dest": "Atlantis City", "reason": "destination"} in unresolved
    assert {"airport": "LHR", "airline": "ZZ", "dest": "JFK Page", "reason": "airline"} in unresolved


def test_self_route_dropped():
    routes, _ = merge_routes({"LHR": [row("BA", "LHR Page")]}, res_airport, res_airline, fetched={"LHR"})
    assert routes == {}


def test_airport_resolver_order():
    links = {"Heathrow": {"title": "Heathrow Airport", "qid": "Q8691"},
             "Some Airport": {"title": "Some Airport", "qid": "Q5"},
             "London": {"title": "London", "qid": "Q84"}}
    wd = {"Q8691": {"iata": ["LHR"]}, "Q5": {"iata": ["XXX", "SOM"]}, "Q84": {"iata": []}}
    title_to_iata = {"Heathrow Airport": "LHR"}
    resolve = make_airport_resolver(links, wd, title_to_iata, valid={"LHR", "SOM", "FAO"},
                                    overrides={"Faro Intl": "FAO"})
    assert resolve("Heathrow", "London–Heathrow") == "LHR"
    assert resolve("Some Airport", "Some") == "SOM"   # first code that is a known airport
    assert resolve("London", "London") is None        # city article, no airport code
    assert resolve("Faro Intl", "Faro") == "FAO"      # curated override
    assert resolve(None, "Faro") is None
