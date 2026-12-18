import gzip
import io
import json
import tarfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from routeatlas_pipeline.adsb.airport_index import AirportIndex
from routeatlas_pipeline.adsb.day import process_tar, read_legs, write_legs
from routeatlas_pipeline.adsb.stream import open_parts, release_candidates
from routeatlas_pipeline.http import Http
from tests.test_legs import JFK, LHR, flight, trace

INDEX_ROWS = [("LHR", 51.4706, -0.4619, 83), ("JFK", 40.6413, -73.7781, 13)]


def make_tar(members: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, obj in members.items():
            data = gzip.compress(json.dumps(obj).encode())
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        heat = tarfile.TarInfo("./heatmap/00.bin.ttf")
        heat.size = 3
        tf.addfile(heat, io.BytesIO(b"xyz"))
    return buf.getvalue()


@pytest.mark.parametrize("workers", [1, 2])
def test_process_tar_two_traces(workers):
    blob = make_tar({"./traces/bc/trace_full_400abc.json": trace(flight(0, LHR, JFK, "BAW117")),
                     "./traces/c3/trace_full_a1b2c3.json": trace(flight(0, LHR, JFK, "N123AB"), hex_="a1b2c3")})
    legs = process_tar(io.BytesIO(blob), INDEX_ROWS, workers=workers)
    assert [(l.hex, l.dep, l.arr, l.callsign) for l in legs] == [("400abc", "LHR", "JFK", "BAW117")]


def test_legs_roundtrip(tmp_path):
    legs = process_tar(io.BytesIO(make_tar({"./traces/bc/trace_full_400abc.json": trace(flight(0, LHR, JFK, "BAW117"))})),
                       INDEX_ROWS, workers=1)
    write_legs(tmp_path / "l.csv.gz", legs)
    assert read_legs(tmp_path / "l.csv.gz") == legs


class _Parts:
    def __init__(self, parts: dict):
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                body = parts.get(self.path)
                self.send_response(200 if body is not None else 404)
                self.end_headers()
                if body is not None:
                    self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


def test_parts_concatenated(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    srv = _Parts({"/d.tar.aa": b"hello ", "/d.tar.ab": b"world"})
    http = Http(min_interval=0, sleep=lambda s: None, max_tries=1)
    with open_parts(http, srv.base + "/d.tar") as f:
        assert f.read() == b"hello world"
    assert open_parts(http, srv.base + "/missing.tar") is None
    srv.httpd.shutdown()


def test_release_candidates_prod_first():
    import datetime as dt
    c = release_candidates(dt.date(2025, 12, 20))
    assert c[0] == ("https://github.com/adsblol/globe_history_2025/releases/download/"
                    "v2025.12.20-planes-readsb-prod-0/v2025.12.20-planes-readsb-prod-0.tar")
    assert any("globe_history_2026" in u and "staging" in u for u in c)


def test_read_legs_keeps_only_known_operators(tmp_path):
    from routeatlas_pipeline.adsb.legs import Leg
    legs = [Leg("a1", "BAW1", "BAW", "1", "LHR", "JFK", 1.0, 2.0, "B77W", None, False, False),
            Leg("a2", "FDX5", "FDX", "5", "MEM", "JFK", 1.0, 2.0, "B763", None, False, False)]
    write_legs(tmp_path / "l.csv.gz", legs)
    kept = read_legs(tmp_path / "l.csv.gz", keep_ops={"BAW"})
    assert [l.operator for l in kept] == ["BAW"]
    assert read_legs(tmp_path / "l.csv.gz") == legs
