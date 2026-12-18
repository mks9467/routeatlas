import json
from pathlib import Path

from routeatlas_pipeline.airports import Airport
from routeatlas_pipeline.climate import normals, raw_entry, refresh_climate

FIX = json.loads((Path(__file__).parent / "fixtures" / "power_lhr.json").read_text())
ENTRY = raw_entry(FIX)
GRID_FT = 87.34 / 0.3048


def test_raw_entry_keeps_grid_and_parameters():
    assert abs(ENTRY["g"] - 87.34) < 0.01
    assert ENTRY["t"][6] == 17.77 and ENTRY["r"][6] == 10.55 and ENTRY["p"][0] == 2.2 and ENTRY["c"][0] == 75.09


def test_london_july():
    hi, lo, pr, cl = normals(ENTRY, GRID_FT)[6]
    assert abs(hi - 23.0) <= 0.3 and abs(lo - 12.5) <= 0.3


def test_full_correction_when_airport_above_grid():
    base, high = normals(ENTRY, GRID_FT), normals(ENTRY, GRID_FT + 1000 / 0.3048)
    assert abs((base[6][0] - high[6][0]) - 6.5) <= 0.1
    assert abs((base[0][1] - high[0][1]) - 6.5) <= 0.1


def test_half_correction_when_airport_below_grid():
    base = normals(ENTRY, GRID_FT)
    low = normals({**ENTRY, "g": ENTRY["g"] + 1000}, GRID_FT)
    assert abs((low[6][0] - base[6][0]) - 3.25) <= 0.1


def test_precip_and_cloud():
    m = normals(ENTRY, GRID_FT)
    assert m[0][2] == 68 and m[0][3] == 75
    assert normals(ENTRY, None)[6][0] == normals(ENTRY, GRID_FT)[6][0]


class FakeHttp:
    def __init__(self):
        self.calls = 0

    def get_json(self, url, params=None):
        self.calls += 1
        return FIX


def _ap(code):
    return Airport(code, None, code, "", "GB", "EU", 51.47, -0.45, 83, "large", True, None)


def test_missing_and_old_format_entries_fetched():
    http = FakeHttp()
    cache = {"LHR": ENTRY, "LGW": [[0, 0, 0, 0]] * 12}
    out = refresh_climate(http, cache, {"LHR": _ap("LHR"), "LGW": _ap("LGW"), "STN": _ap("STN")})
    assert http.calls == 2
    assert out["LGW"]["g"] == ENTRY["g"] and set(out) >= {"LHR", "LGW", "STN"}


def test_errors_reported_not_fatal():
    class Boom:
        def get_json(self, url, params=None):
            raise RuntimeError("down")

    out = refresh_climate(Boom(), {}, {"LGW": _ap("LGW")})
    assert "LGW" not in out and out.get("_errors") == ["LGW"]


def test_checkpoint_called_every_100():
    seen = []
    aps = {f"A{i:02d}": _ap(f"A{i:02d}") for i in range(250)}
    refresh_climate(FakeHttp(), {}, aps, checkpoint=lambda out: seen.append(len(out)))
    assert seen == [100, 200]
