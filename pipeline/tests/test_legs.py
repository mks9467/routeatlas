from routeatlas_pipeline.adsb.airport_index import AirportIndex
from routeatlas_pipeline.adsb.legs import extract_legs

INDEX = AirportIndex([("LHR", 51.4706, -0.4619, 83), ("JFK", 40.6413, -73.7781, 13),
                      ("BOS", 42.3656, -71.0096, 20), ("DEN", 39.8561, -104.6737, 5434)])
T0 = 1_797_379_200.0  # 2026-12-16T00:00:00Z


def pt(t, lat, lon, alt, flags=0, flight=None):
    details = {"flight": flight.ljust(8)} if flight else None
    return [t, lat, lon, alt, 250.0, 90.0, flags, 0, details]


def flight(t, a, b, callsign, flags_first=0):
    """Ground roll at a, climb, cruise, descend, ground at b."""
    (la1, lo1), (la2, lo2) = a, b
    mid = ((la1 + la2) / 2, (lo1 + lo2) / 2)
    return [pt(t, la1, lo1, "ground", flags_first, callsign),
            pt(t + 300, la1 + 0.001, lo1, "ground"),
            pt(t + 600, la1 + 0.01, lo1 + 0.01, 1500),
            pt(t + 900, la1 + 0.1, lo1 + 0.1, 12000, 0, callsign),
            pt(t + 3600, mid[0], mid[1], 37000),
            pt(t + 7000, la2 + 0.1, lo2 + 0.1, 9000),
            pt(t + 7300, la2 + 0.01, lo2 + 0.01, 1200),
            pt(t + 7600, la2, lo2, "ground", 0, callsign)]


LHR, JFK, BOS = (51.4706, -0.4619), (40.6413, -73.7781), (42.3656, -71.0096)


def trace(points, t="B77W", r="G-STBA", hex_="400abc"):
    return {"icao": hex_, "r": r, "t": t, "timestamp": T0, "trace": points}


def test_single_leg():
    legs = extract_legs(trace(flight(0, LHR, JFK, "BAW117")), INDEX)
    assert len(legs) == 1
    leg = legs[0]
    assert (leg.dep, leg.arr, leg.operator, leg.flight_no, leg.callsign) == ("LHR", "JFK", "BAW", "117", "BAW117")
    assert leg.off_ts == T0 + 600 and leg.on_ts == T0 + 7300
    assert leg.actype == "B77W" and leg.reg == "G-STBA" and leg.hex == "400abc"
    assert not leg.partial_start and not leg.partial_end


def test_two_legs_new_leg_flag():
    pts = flight(0, LHR, JFK, "BAW117") + flight(10000, JFK, BOS, "BAW4501", flags_first=2)
    legs = extract_legs(trace(pts), INDEX)
    assert [(l.dep, l.arr, l.callsign) for l in legs] == [("LHR", "JFK", "BAW117"), ("JFK", "BOS", "BAW4501")]


def test_ground_gap_splits_legs_without_flag():
    pts = flight(0, LHR, JFK, "BAW117") + flight(7600 + 3600, JFK, BOS, "BAW4501")
    legs = extract_legs(trace(pts), INDEX)
    assert [(l.dep, l.arr) for l in legs] == [("LHR", "JFK"), ("JFK", "BOS")]


def test_partial_start():
    pts = [pt(5, 50.0, -30.0, 37000, 0, "BAW117"), pt(3000, 45.0, -60.0, 36000),
           pt(7000, JFK[0] + 0.1, JFK[1] + 0.1, 9000), pt(7300, JFK[0] + 0.01, JFK[1] + 0.01, 1200),
           pt(7600, JFK[0], JFK[1], "ground")]
    leg = extract_legs(trace(pts), INDEX)[0]
    assert leg.partial_start and leg.dep is None and leg.arr == "JFK"


def test_partial_end():
    pts = flight(0, LHR, JFK, "BAW117")[:5] + [pt(86390, 45.0, -50.0, 38000)]
    leg = extract_legs(trace(pts), INDEX)[0]
    assert leg.partial_end and leg.dep == "LHR" and leg.arr is None


def test_non_airline_callsign_dropped():
    assert extract_legs(trace(flight(0, LHR, JFK, "N123AB")), INDEX) == []


def test_missing_callsign_dropped():
    pts = [p[:8] + [None] for p in flight(0, LHR, JFK, "BAW117")]
    assert extract_legs(trace(pts), INDEX) == []


def test_landing_far_from_airport_gives_arr_none():
    far = (41.5, -75.5)  # ~150 km from JFK
    leg = extract_legs(trace(flight(0, LHR, far, "BAW117")), INDEX)[0]
    assert leg.dep == "LHR" and leg.arr is None and not leg.partial_end


def test_high_elevation_airport_low_point():
    # Denver: no ground points, first point at 6,500 ft (about 1,000 ft above the field)
    den = (39.8561, -104.6737)
    pts = [pt(0, den[0] + 0.01, den[1], 6500, 0, "UAL123"), pt(600, den[0] + 0.2, den[1], 15000),
           pt(4000, 41.9, -87.9, 35000), pt(7000, 41.98, -87.91, 1000), pt(7300, 41.978, -87.905, "ground")]
    leg = extract_legs(trace(pts), INDEX)[0]
    assert leg.dep == "DEN"


def test_index_nearest():
    assert INDEX.nearest(51.47, -0.45, 10.0)[0] == "LHR"
    assert INDEX.nearest(51.20, -0.45, 10.0) is None
    assert INDEX.elevation("DEN") == 5434
