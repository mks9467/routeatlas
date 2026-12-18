"""Fast nearest-airport lookup on a 1-degree grid."""
from __future__ import annotations

import math
from collections import defaultdict

from ..geo import distance_km


class AirportIndex:
    def __init__(self, rows):
        self.grid: dict[tuple[int, int], list] = defaultdict(list)
        self.elev: dict[str, int] = {}
        for code, lat, lon, elev in rows:
            self.grid[(math.floor(lat), math.floor(lon))].append((code, lat, lon))
            self.elev[code] = int(elev or 0)

    def nearest(self, lat: float, lon: float, max_km: float = 10.0):
        best = None
        cy, cx = math.floor(lat), math.floor(lon)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for code, la, lo in self.grid.get((cy + dy, cx + dx), ()):
                    d = distance_km(lat, lon, la, lo)
                    if d <= max_km and (best is None or d < best[1]):
                        best = (code, d)
        return best

    def elevation(self, code: str) -> int:
        return self.elev.get(code, 0)
