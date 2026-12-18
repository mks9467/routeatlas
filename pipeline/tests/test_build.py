import datetime as dt
import json

from routeatlas_pipeline.airlines import Airline
from routeatlas_pipeline.airports import Airport
from routeatlas_pipeline.build import build_files, next_refresh_date, write_files
from routeatlas_pipeline.qa import qa_check
from routeatlas_pipeline.routes import SEASONAL, CarrierInfo, Route

NOW = dt.datetime(2026, 12, 18, 12, 0, tzinfo=dt.timezone.utc)


def ap(code, lat, lon, cc="GB", ct="EU"):
    return Airport(code, "E" + code, f"{code} Airport", f"{code} City", cc, ct, lat, lon, 100, "large", True,
                   f"{code} Airport", tz="Europe/London")


AIRPORTS = {"LHR": ap("LHR", 51.47, -0.46), "JFK": ap("JFK", 40.64, -73.78, "US", "NA"),
            "DXB": ap("DXB", 25.25, 55.36, "AE", "AS"), "ZZZ": ap("ZZZ", 0, 0)}
COUNTRIES = {"GB": {"n": "United Kingdom", "ct": "EU"}, "US": {"n": "United States", "ct": "NA"},
             "AE": {"n": "United Arab Emirates", "ct": "AS"}, "FR": {"n": "France", "ct": "EU"}}
AIRLINES = {k: Airline(k, n, k, "X" + k, None, al, False, None, n, "#123456", None)
            for k, n, al in [("BA", "British Airways", "oneworld"), ("EK", "Emirates", None), ("AA", "American", "oneworld")]}


def routes(extra=()):
    r = {("JFK", "LHR"): Route("JFK", "LHR", {"BA": CarrierInfo(0, sides={"JFK", "LHR"}),
                                             "AA": CarrierInfo(SEASONAL, begins="2027-03-29", sides={"JFK", "LHR"})}),
         ("DXB", "LHR"): Route("DXB", "LHR", {"EK": CarrierInfo(0, sides={"DXB", "LHR"})})}
    for a, b, al in extra:
        r[(a, b)] = Route(a, b, {al: CarrierInfo(0, sides={a, b})})
    return r


def build(**kw):
    return build_files(AIRPORTS, COUNTRIES, AIRLINES, kw.pop("routes", routes()), now=NOW, **kw)


def test_contract_shapes():
    files = build()
    rs = files["routes.json"]
    assert [(r["a"], r["b"]) for r in rs] == [("DXB", "LHR"), ("JFK", "LHR")]
    for r in rs:
        assert set(r) == {"a", "b", "d", "t", "to", "s"} and r["a"] < r["b"]
    jfk = rs[1]
    assert abs(jfk["d"] - 5540) < 30 and jfk["t"][0] < jfk["t"][1]  # a=JFK: JFK->LHR (eastbound) is quicker
    assert jfk["to"] == [0, 0]
    assert jfk["s"] == [{"al": "AA", "f": SEASONAL, "bg": "2027-03-29", "en": None, "rs": None},
                        {"al": "BA", "f": 0, "bg": None, "en": None, "rs": None}]


def test_airports_only_with_routes():
    files = build()
    codes = [a["i"] for a in files["airports.json"]]
    assert codes == ["DXB", "JFK", "LHR"]
    lhr = files["airports.json"][2]
    assert set(lhr) == {"i", "c", "n", "m", "cc", "ct", "la", "lo", "tz", "el", "k", "w", "we", "g"}
    assert set(files["countries.json"]) == {"GB", "US", "AE"}
    assert [a["id"] for a in files["airlines.json"]] == ["AA", "BA", "EK"]


def test_metro_and_wiki_dates():
    files = build(metros={"LON": ["LHR", "LGW"]}, wiki_dates={"LHR": "2026-12-17"})
    lhr = [a for a in files["airports.json"] if a["i"] == "LHR"][0]
    assert lhr["g"] == "LON" and lhr["we"] == "2026-12-17"


def test_schedule_buckets_and_observed_time():
    sched = {"LHR": {"JFK": {"*": {"bt": 480, "g": [127] * 12}}}}
    files = build(schedules=sched)
    buckets = [k for k in files if k.startswith("schedules/")]
    assert len(buckets) == 32
    found = [files[k] for k in buckets if "LHR" in files[k]]
    assert found and found[0]["LHR"]["JFK"]["*"]["bt"] == 480
    jfk = [r for r in files["routes.json"] if r["b"] == "LHR" and r["a"] == "JFK"][0]
    assert jfk["t"][1] == 480 and jfk["to"] == [0, 1]   # B->A (LHR->JFK) observed


def test_climate_flattened():
    clim = {"LHR": [[7.0, 1.0, 68, 75]] * 12, "ZZZ": [[0, 0, 0, 0]] * 12}
    files = build(climate=clim)
    assert set(files["climate.json"]) == {"LHR"}
    assert len(files["climate.json"]["LHR"]) == 48


def test_changes_diff():
    prev = build()
    files = build(routes=routes([("DXB", "JFK", "EK")]), previous=prev)
    assert files["changes.json"]["added"] == [["DXB", "JFK", "EK"]]
    assert files["changes.json"]["removed"] == []
    new = routes()
    del new[("JFK", "LHR")].carriers["AA"]
    files2 = build(routes=new, previous=prev)
    assert files2["changes.json"]["removed"] == [["JFK", "LHR", "AA"]]
    assert files2["changes.json"]["since"] == prev["meta.json"]["built"]


def test_meta_version_and_next():
    first = build()
    assert first["meta.json"]["version"] == "2026-12-18.1"
    second = build(previous=first)
    assert second["meta.json"]["version"] == "2026-12-18.2"
    assert first["meta.json"]["next"] == "2027-01-01"
    assert first["meta.json"]["counts"]["routes"] == 2


def test_next_refresh_date():
    assert next_refresh_date(dt.date(2026, 12, 18)) == "2027-01-01"
    assert next_refresh_date(dt.date(2027, 1, 3)) == "2027-01-15"
    assert next_refresh_date(dt.date(2027, 1, 1)) == "2027-01-15"
    assert next_refresh_date(dt.date(2027, 1, 15)) == "2027-02-01"


def test_write_is_deterministic(tmp_path):
    files = build(schedules={"LHR": {"JFK": {"*": {"bt": 480}}}})
    write_files(tmp_path / "a", files)
    write_files(tmp_path / "b", files)
    for f in files:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
    rows = json.loads((tmp_path / "a" / "routes.json").read_text())
    assert len(rows) == 2
    lines = (tmp_path / "a" / "routes.json").read_text().splitlines()
    assert lines[0] == "[" and lines[-1] == "]" and len(lines) == 4


def test_qa_blocks_shrink():
    prev = {"routes.json": [{}] * 100, "airports.json": [{}] * 50}
    report, ok = qa_check({"routes.json": [{}] * 85, "airports.json": [{}] * 50}, prev)
    assert ok is False and "routes" in report.lower()
    report, ok = qa_check({"routes.json": [{}] * 95, "airports.json": [{}] * 50}, prev)
    assert ok is True


def test_qa_airport_drop_and_first_run():
    prev = {"routes.json": [{}] * 100, "airports.json": [{}] * 100}
    assert qa_check({"routes.json": [{}] * 100, "airports.json": [{}] * 94}, prev)[1] is False
    assert qa_check({"routes.json": [{}] * 10, "airports.json": [{}] * 10}, None)[1] is True


def test_qa_schedule_coverage_collapse():
    prev = {"routes.json": [{}] * 100, "airports.json": [{}] * 10, "meta.json": {"counts": {"scheduled_routes": 80}}}
    new = {"routes.json": [{}] * 100, "airports.json": [{}] * 10, "meta.json": {"counts": {"scheduled_routes": 30}}}
    assert qa_check(new, prev)[1] is False
