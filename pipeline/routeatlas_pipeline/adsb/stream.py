"""Stream one day of the adsb.lol archive (split tar parts on GitHub releases) without touching disk."""
from __future__ import annotations

import datetime as dt
import io
from typing import BinaryIO

from ..http import HttpError

GH = "https://github.com/adsblol/globe_history_{year}/releases/download/{tag}/{tag}.tar"


def release_candidates(day: dt.date) -> list[str]:
    out = []
    for kind in ("prod", "staging"):
        tag = f"v{day:%Y.%m.%d}-planes-readsb-{kind}-0"
        for year in (day.year, day.year + 1):
            out.append(GH.format(year=year, tag=tag))
    return out


def _suffix(i: int) -> str:
    return "." + chr(ord("a") + i // 26) + chr(ord("a") + i % 26)


def _open_part(http, base: str, i: int):
    try:
        return http.open_stream(base + _suffix(i))
    except HttpError as e:
        if e.status == 404:
            return None
        raise


class _Concat(io.RawIOBase):
    def __init__(self, http, base: str, first):
        self.http, self.base, self.cur, self.idx = http, base, first, 0

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        while self.cur is not None:
            n = self.cur.readinto(b)
            if n:
                return n
            self.cur.close()
            self.idx += 1
            self.cur = _open_part(self.http, self.base, self.idx)
        return 0

    def close(self) -> None:
        if self.cur is not None:
            self.cur.close()
            self.cur = None
        super().close()


def open_parts(http, base: str) -> BinaryIO | None:
    first = _open_part(http, base, 0)
    if first is None:
        return None
    return io.BufferedReader(_Concat(http, base, first), buffer_size=1 << 20)


def open_day(http, day: dt.date) -> tuple[BinaryIO, str]:
    for base in release_candidates(day):
        stream = open_parts(http, base)
        if stream is not None:
            return stream, base
    raise FileNotFoundError(f"no adsb.lol archive found for {day}")
