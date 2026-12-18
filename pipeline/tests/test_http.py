import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from routeatlas_pipeline.http import UA, Http, HttpError


class _Server:
    """Tiny local server: `script` is a list of (status, headers, body) answers."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                outer.calls.append(dict(self.headers))
                status, headers, body = outer.script.pop(0) if len(outer.script) > 1 else outer.script[0]
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/x"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture(autouse=True)
def _no_proxy_for_localhost(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")


def _client(**kw):
    return Http(min_interval=0, sleep=lambda s: None, **kw)


def test_retries_after_429():
    body = json.dumps({"ok": True}).encode()
    srv = _Server([(429, {"retry-after": "0"}, b"slow down"),
                   (429, {"retry-after": "0"}, b"slow down"),
                   (200, {"content-type": "application/json"}, body)])
    try:
        assert _client().get_json(srv.url) == {"ok": True}
        assert len(srv.calls) == 3
        assert all(c.get("User-Agent") == UA for c in srv.calls)
    finally:
        srv.close()


def test_gives_up():
    srv = _Server([(429, {"retry-after": "0"}, b"no")])
    try:
        with pytest.raises(HttpError) as err:
            _client(max_tries=3).get_json(srv.url)
        assert err.value.status == 429
        assert len(srv.calls) == 3
    finally:
        srv.close()


def test_404_not_retried():
    srv = _Server([(404, {}, b"missing")])
    try:
        with pytest.raises(HttpError) as err:
            _client().get_bytes(srv.url)
        assert err.value.status == 404
        assert len(srv.calls) == 1
    finally:
        srv.close()


def test_params_are_encoded():
    srv = _Server([(200, {}, b"[]")])
    try:
        assert _client().get_json(srv.url, {"titles": "A|B"}) == []
    finally:
        srv.close()


def test_open_stream_reads_body():
    srv = _Server([(200, {}, b"abc" * 1000)])
    try:
        with _client().open_stream(srv.url) as f:
            assert f.read() == b"abc" * 1000
    finally:
        srv.close()


def test_retry_logged():
    import io
    log = io.StringIO()
    srv = _Server([(429, {"retry-after": "0"}, b"x"), (200, {}, b"[]")])
    try:
        Http(min_interval=0, sleep=lambda s: None, log=log).get_json(srv.url)
        assert "429" in log.getvalue()
    finally:
        srv.close()
