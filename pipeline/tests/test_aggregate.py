import datetime as dt

from routeatlas_pipeline.adsb.aggregate import TAXI_OUT_MIN, aggregate, infer_ends, stitch
from routeatlas_pipeline.adsb.legs import Leg
from routeatlas_pipeline.airlines import Airline
from routeatlas_pipeline.routes import NOT_SEEN, SEASONAL, CarrierInfo, Route

UTC = dt.timezone.utc
TZ = {"LHR": "Europe/London", "JFK": "America/New_York", "ORD": "America/Chicago", "SLC": "America/Denver",
      "BOS": "America/New_York", "DXB": "Asia/Dubai", "CDG": "Europe/Paris"}


def airline(id_, icao, parent=None):
    return Airline(id_, id_, None if "+" in id_ else id_, icao, None, None, False, None, None, "#000000", parent)


AIRLINES = {k: airline(k, i) for k, i in
            [("BA", "BAW"), ("AA", "AAL"), ("UA", "UAL"), ("DL", "DAL"), ("EK", "UAE"), ("AF", "AFR")]}
AIRLINES["UA+"] = airline("UA+", None, "UA")
AIRLINES["DL+"] = airline("DL+", None, "DL")
OPERATORS = {"SKW": ["DL+", "UA+", "AA+", "AS"]}


def routes(**extra):
    r = {("JFK", "LHR"): Route("JFK", "LHR", {"BA": CarrierInfo(), "AA": CarrierInfo()}),
         ("ORD", "SLC"): Route("ORD", "SLC", {"UA+": CarrierInfo()}),
         ("BOS", "SLC"): Route("BOS", "SLC", {"UA+": CarrierInfo(), "DL+": CarrierInfo()}),
         ("CDG", "LHR"): Route("CDG", "LHR", {"AF": CarrierInfo(), "BA": CarrierInfo()}),
         ("CDG", "JFK"): Route("CDG", "JFK", {"AF": CarrierInfo()})}
    r.update(extra)
    return r


def gate(dep, local: dt.datetime):
    """A leg whose gate departure is `local` time at the origin (takeoff = gate + taxi)."""
    from zoneinfo import ZoneInfo
    return local.replace(tzinfo=ZoneInfo(TZ[dep])).astimezone(UTC) + dt.timedelta(minutes=TAXI_OUT_MIN)


def leg(dep, arr, off_utc, op="BAW", fno="117", actype="B77W", dur=420, hex_="400abc", ps=False, pe=False):
    t = off_utc.timestamp()
    return Leg(hex_, f"{op}{fno}", op, fno, dep, arr, t, t + dur * 60, actype, None, ps, pe)


def week(monday: dt.date, n=1):
    return [monday + dt.timedelta(days=i) for i in range(7 * n)]


def run(legs, days, rts=None):
    return aggregate(legs, days, TZ, rts or routes(), AIRLINES, OPERATORS, today=max(days))


def test_local_weekday_near_midnight():
    # JFK gate departure Saturday 23:30 local (03:30 UTC Sunday)
    off = gate("JFK", dt.datetime(2026, 7, 4, 23, 30))
    sched, *_ = run([leg("JFK", "LHR", off)], week(dt.date(2026, 6, 29)))
    s = sched["JFK"]["LHR"]["*"]
    assert s["g"][6] == 1 << 5  # July, Saturday
    assert s["dt"] == ["23:30"]
    assert "BA" in sched["JFK"]["LHR"]


def test_dst_change():
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(2026, 3, 28, 6, 30))),
            leg("LHR", "JFK", gate("LHR", dt.datetime(2026, 3, 29, 6, 30)))]
    sched, *_ = run(legs, week(dt.date(2026, 3, 23)))
    s = sched["LHR"]["JFK"]["BA"]
    assert s["g"][2] == (1 << 5) | (1 << 6)
    assert s["dt"] == ["06:30"]


def test_month_grid_threshold():
    one = [leg("LHR", "JFK", gate("LHR", dt.datetime(2026, 7, 6, 9, 0)))]
    two_weeks = week(dt.date(2026, 7, 6), 2)
    four_weeks = week(dt.date(2026, 7, 6), 4)
    assert run(one, two_weeks)[0]["LHR"]["JFK"]["*"]["g"][6] & 1
    assert not run(one, four_weeks)[0]["LHR"]["JFK"]["*"]["g"][6] & 1


def test_current_days():
    days = week(dt.date(2026, 9, 7), 6)
    mondays = [d for d in days if d.weekday() == 0]
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(m.year, m.month, m.day, 9))) for m in mondays[4:]]
    tue = days[1]
    legs.append(leg("LHR", "JFK", gate("LHR", dt.datetime(tue.year, tue.month, tue.day, 9))))
    s = run(legs, days)[0]["LHR"]["JFK"]["*"]
    assert s["cd"] == 1            # Monday only
    assert s["fw"] == 0.5          # 2 flights in the last 4 sampled weeks
    assert s["wk"] == 3


def test_dep_time_clusters():
    d = dt.date(2026, 9, 7)
    times = [(8, 0), (8, 10), (8, 5), (18, 0), (18, 15), (13, 0)]
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(d.year, d.month, d.day + i % 7, h, m)))
            for i, (h, m) in enumerate(times)]
    s = run(legs, week(d))[0]["LHR"]["JFK"]["*"]
    assert s["dt"] == ["08:05", "13:00", "18:00"]   # each cluster holds at least 15% of departures


def test_aircraft_shares_and_block_time():
    d = dt.date(2026, 9, 7)
    types = ["B77W"] * 6 + ["A35K"] * 3 + ["B788"] + [None] * 5
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(2026, 9, 7 + i % 7, 9, i)), actype=t, dur=400)
            for i, t in enumerate(types)]
    s = run(legs, week(d))[0]["LHR"]["JFK"]["*"]
    assert s["ac"] == [["B77W", 0.6], ["A35K", 0.3], ["B788", 0.1]]
    assert s["bt"] == 420
    assert s["ls"] == "2026-09-13"


def test_attribution_single_and_ambiguous():
    d = dt.date(2026, 9, 7)
    off = gate("ORD", dt.datetime(2026, 9, 8, 7, 0))
    legs = [leg("ORD", "SLC", off, op="SKW", fno="5000", actype="E75L"),
            leg("SLC", "BOS", gate("SLC", dt.datetime(2026, 9, 8, 9)), op="SKW", fno="5100", actype="E75L")]
    sched, *_ = run(legs, week(d))
    assert set(sched["ORD"]["SLC"]) == {"*", "UA+"}
    assert set(sched["SLC"]["BOS"]) == {"*"}


def test_unknown_operator_ignored():
    legs = [leg("JFK", "LHR", gate("JFK", dt.datetime(2026, 9, 8, 21)), op="FDX", fno="5")]
    sched, *_ = run(legs, week(dt.date(2026, 9, 7)))
    assert "JFK" not in sched


def test_observed_only_rules():
    days = week(dt.date(2026, 9, 7), 3)
    dates = [days[0], days[2], days[9], days[16]]                      # 4 dates across 3 weeks
    rts = routes(**{"DXB|JFK": None})
    rts.pop("DXB|JFK")
    rts[("DXB", "JFK")] = Route("DXB", "JFK", {"BA": CarrierInfo()})   # BA is listed at both LHR and DXB
    legs = [leg("LHR", "DXB", gate("LHR", dt.datetime(x.year, x.month, x.day, 14))) for x in dates]
    _, _, observed_only, _ = run(legs, days, rts)
    assert observed_only == {("DXB", "LHR"): {"BA"}}
    # too few weeks
    assert run(legs[:3], days, rts)[2] == {}
    # business jets do not count
    jets = [leg("LHR", "DXB", gate("LHR", dt.datetime(x.year, x.month, x.day, 14)), actype="C68A") for x in dates]
    assert run(jets, days, rts)[2] == {}
    # the airline must already serve both airports on Wikipedia
    assert run(legs, days)[2] == {}


def test_unlisted_airline_on_listed_route_is_ignored():
    off = gate("ORD", dt.datetime(2026, 9, 8, 7, 0))
    sched, *_ = run([leg("ORD", "SLC", off, op="DAL", fno="99", actype="A321")], week(dt.date(2026, 9, 7)))
    assert "ORD" not in sched


def test_not_seen_requires_coverage():
    days = week(dt.date(2026, 8, 3), 6)
    seen = []
    for x in days[::2]:
        seen.append(leg("LHR", "JFK", gate("LHR", dt.datetime(x.year, x.month, x.day, 9))))           # BA
        seen.append(leg("CDG", "LHR", gate("CDG", dt.datetime(x.year, x.month, x.day, 9)), op="AFR"))  # AF
        seen.append(leg("CDG", "JFK", gate("CDG", dt.datetime(x.year, x.month, x.day, 13)), op="AFR"))
        seen.append(leg("LHR", "CDG", gate("LHR", dt.datetime(x.year, x.month, x.day, 7)), fno="304"))  # BA
    _, flags, _, coverage = run(seen, days)
    assert coverage["LHR"] >= 0.5 and coverage["JFK"] >= 0.5
    assert flags == {"JFK|LHR": {"AA": NOT_SEEN}}
    # no coverage at all -> nothing flagged
    _, flags, _, coverage = run([], days)
    assert flags == {}


def test_not_seen_skips_seasonal_seen_in_window():
    days = week(dt.date(2026, 1, 5), 1) + week(dt.date(2026, 8, 3), 6)
    rts = routes()
    rts[("JFK", "LHR")].carriers["AA"] = CarrierInfo(SEASONAL)
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(2026, 1, 6, 9)), op="AAL", fno="100")]
    for x in days[7::2]:
        legs.append(leg("LHR", "JFK", gate("LHR", dt.datetime(x.year, x.month, x.day, 9))))
        legs.append(leg("CDG", "LHR", gate("CDG", dt.datetime(x.year, x.month, x.day, 9)), op="AFR"))
        legs.append(leg("CDG", "JFK", gate("CDG", dt.datetime(x.year, x.month, x.day, 13)), op="AFR"))
    _, flags, _, _ = run(legs, days, rts)
    assert "AA" not in flags.get("JFK|LHR", {})


def test_stitch_midnight():
    a = leg("LHR", None, dt.datetime(2026, 12, 15, 22, 0, tzinfo=UTC), dur=119, pe=True)
    b = leg(None, "JFK", dt.datetime(2026, 12, 16, 0, 0, 5, tzinfo=UTC), dur=300, ps=True)
    out = stitch([b, a])
    assert len(out) == 1
    assert (out[0].dep, out[0].arr, out[0].off_ts, out[0].on_ts) == ("LHR", "JFK", a.off_ts, b.on_ts)


def test_infer_ends_from_callsign():
    base = dt.datetime(2026, 12, 14, 9, tzinfo=UTC)
    full = [leg("LHR", "JFK", base + dt.timedelta(days=i)) for i in range(2)]
    half = leg(None, "JFK", base + dt.timedelta(days=3), ps=True)
    other = leg(None, "BOS", base + dt.timedelta(days=4), ps=True)
    out = infer_ends(full + [half, other])
    assert out[2].dep == "LHR" and out[3].dep is None


def test_unsampled_cells_filled_from_neighbouring_months():
    # sampled: a full week in each of May, June and July, except June's Thursday is missing from the archive
    days = week(dt.date(2026, 5, 11)) + [d for d in week(dt.date(2026, 6, 8)) if d.weekday() != 3] + week(dt.date(2026, 7, 13))
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(x.year, x.month, x.day, 9))) for x in days]
    g = run(legs, days)[0]["LHR"]["JFK"]["*"]["g"]
    assert g[4] == 127 and g[6] == 127
    assert g[5] == 127          # June Thursday never sampled: taken from May and July


def test_unsampled_cell_stays_off_when_neighbours_disagree():
    days = week(dt.date(2026, 5, 11)) + [d for d in week(dt.date(2026, 6, 8)) if d.weekday() != 3] + week(dt.date(2026, 7, 13))
    legs = [leg("LHR", "JFK", gate("LHR", dt.datetime(x.year, x.month, x.day, 9))) for x in days if not (x.month == 7 and x.weekday() == 3)]
    g = run(legs, days)[0]["LHR"]["JFK"]["*"]["g"]
    assert not g[5] & (1 << 3)
