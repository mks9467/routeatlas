import json
from pathlib import Path

from routeatlas_pipeline.airports import Airport
from routeatlas_pipeline.climate import monthly, refresh_climate

FIX = json.loads((Path(__file__).parent / "fixtures" / "power_lhr.json").read_text())
GRID_ELEV_FT = 87.34 / 0.3048


def test_london_july():
    m = monthly(FIX, GRID_ELEV_FT)
    hi, lo, pr, cl = m[6]
    assert abs(hi - 23.0) <= 0.3
    assert abs(lo - 12.5) <= 0.3
    assert len(m) == 12


def test_lapse():
    base = monthly(FIX, GRID_ELEV_FT)
    high = monthly(FIX, GRID_ELEV_FT + 1000 / 0.3048)
    assert abs((base[6][0] - high[6][0]) - 6.5) < 0.05
    assert abs((base[0][1] - high[0][1]) - 6.5) < 0.05


def test_precip_monthly():
    m = monthly(FIX, GRID_ELEV_FT)
    assert m[0][2] == 68  # 2.2 mm/day * 31 days
    assert m[0][3] == 75  # cloud %


def test_unknown_elevation_uses_grid():
    assert monthly(FIX, None)[6][0] == monthly(FIX, GRID_ELEV_FT)[6][0]


class FakeHttp:
    def __init__(self):
        self.calls = 0

    def get_json(self, url, params=None):
        self.calls += 1
        return FIX


def _ap(code):
    return Airport(code, None, code, "", "GB", "EU", 51.47, -0.45, 83, "large", True, None)


def test_missing_codes_only():
    http = FakeHttp()
    cache = {"LHR": [[0, 0, 0, 0]] * 12}
    out = refresh_climate(http, cache, {"LHR": _ap("LHR"), "LGW": _ap("LGW")})
    assert http.calls == 1
    assert set(out) >= {"LHR", "LGW"}


def test_errors_reported_not_fatal():
    class Boom:
        def get_json(self, url, params=None):
            raise RuntimeError("down")

    out = refresh_climate(Boom(), {}, {"LGW": _ap("LGW")})
    assert "LGW" not in out
    assert out.get("_errors") == ["LGW"]


def test_checkpoint_called_every_100():
    http = FakeHttp()
    seen = []
    aps = {f"A{i:02d}": _ap(f"A{i:02d}") for i in range(250)}
    refresh_climate(http, {}, aps, checkpoint=lambda out: seen.append(len(out)))
    assert seen == [100, 200]
