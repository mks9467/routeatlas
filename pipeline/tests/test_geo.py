from routeatlas_pipeline.geo import distance_km, estimate_block_minutes, initial_bearing

LHR = (51.4706, -0.4619)
JFK = (40.6413, -73.7781)


def test_lhr_jfk_distance():
    assert abs(distance_km(*LHR, *JFK) - 5540) < 25


def test_westbound_slower_than_eastbound():
    w = estimate_block_minutes(*LHR, *JFK)
    e = estimate_block_minutes(*JFK, *LHR)
    assert w > e
    assert 440 <= w <= 520
    assert 390 <= e <= 450


def test_short_hop_has_floor():
    assert estimate_block_minutes(51.47, -0.46, 51.15, -0.18) >= 35


def test_bearing_westish_for_lhr_jfk():
    b = initial_bearing(*LHR, *JFK)
    assert 280 < b < 300
