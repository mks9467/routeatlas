"""Great-circle helpers and a simple flight-time model."""
from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0088
CRUISE_KMH = 800.0
TAXI_AND_CLIMB_MIN = 30.0
WIND_FACTOR = 0.055
MIN_BLOCK_MIN = 35


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial great-circle bearing in degrees, 0-360 clockwise from north."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def _jet_weight(mid_lat: float) -> float:
    """1 between 20 and 60 degrees latitude, tapering to 0 at 0 and 80."""
    a = abs(mid_lat)
    if a <= 0 or a >= 80:
        return 0.0
    if a < 20:
        return a / 20.0
    if a <= 60:
        return 1.0
    return (80.0 - a) / 20.0


def estimate_block_minutes(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    """Rough gate-to-gate minutes: cruise time adjusted for prevailing westerlies."""
    km = distance_km(lat1, lon1, lat2, lon2)
    airborne = km / CRUISE_KMH * 60.0
    east = math.sin(math.radians(initial_bearing(lat1, lon1, lat2, lon2)))
    weight = _jet_weight((lat1 + lat2) / 2.0)
    minutes = TAXI_AND_CLIMB_MIN + airborne * (1.0 - WIND_FACTOR * east * weight)
    return max(MIN_BLOCK_MIN, round(minutes))
