"""A small, polite HTTP client: identifies itself, spaces requests, honours retry-after."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, BinaryIO, Callable

UA = "RouteAtlasDataBuilder/0.1 (personal open-data route map)"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class HttpError(Exception):
    def __init__(self, status: int | None, url: str, message: str = ""):
        super().__init__(f"HTTP {status} for {url} {message}".strip())
        self.status = status
        self.url = url


class Http:
    def __init__(self, user_agent: str = UA, min_interval: float = 1.0, max_tries: int = 10,
                 timeout: float = 120.0, sleep: Callable[[float], None] = time.sleep, log=None):
        self.user_agent = user_agent
        self.min_interval = min_interval
        self.max_tries = max_tries
        self.timeout = timeout
        self._sleep = sleep
        self._last = 0.0
        self.log = log

    def _pace(self) -> None:
        wait = self._last + self.min_interval - time.monotonic()
        if wait > 0:
            self._sleep(wait)
        self._last = time.monotonic()

    def _open(self, url: str, headers: dict | None = None):
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, **(headers or {})})
        last_status: int | None = None
        for attempt in range(1, self.max_tries + 1):
            self._pace()
            try:
                return urllib.request.urlopen(req, timeout=self.timeout)
            except urllib.error.HTTPError as e:
                last_status = e.code
                if e.code not in RETRY_STATUSES:
                    raise HttpError(e.code, url) from e
                retry_after = e.headers.get("retry-after", "")
                base = float(retry_after) if retry_after.strip().isdigit() else 10.0
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last_status = None
                base = 10.0
                if attempt == self.max_tries:
                    raise HttpError(None, url, str(e)) from e
            if attempt < self.max_tries:
                wait = min(base + 5.0 * attempt, 120.0)
                if self.log is not None:
                    print(f"retry {attempt}/{self.max_tries} after HTTP {last_status} in {wait:.0f}s: {url[:90]}",
                          file=self.log, flush=True)
                self._sleep(wait)
        raise HttpError(last_status, url, f"after {self.max_tries} tries")

    @staticmethod
    def _with_params(url: str, params: dict | None) -> str:
        if not params:
            return url
        return url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)

    def get_bytes(self, url: str, headers: dict | None = None, params: dict | None = None) -> bytes:
        full = self._with_params(url, params)
        with self._open(full, headers) as r:
            return r.read()

    def get_json(self, url: str, params: dict | None = None) -> Any:
        return json.loads(self.get_bytes(url, params=params))

    def open_stream(self, url: str, headers: dict | None = None) -> BinaryIO:
        """Open a streaming response; the caller closes it."""
        return self._open(url, headers)
