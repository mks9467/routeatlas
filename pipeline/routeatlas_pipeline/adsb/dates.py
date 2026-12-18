"""Which days of the archive to process."""
from __future__ import annotations

import datetime as dt


def _second_full_week(year: int, month: int) -> list[dt.date]:
    first = dt.date(year, month, 1)
    monday = first + dt.timedelta(days=(7 - first.weekday()) % 7)
    start = monday + dt.timedelta(days=7)
    return [start + dt.timedelta(days=i) for i in range(7)]


def backfill_dates(today: dt.date, months: int = 12) -> list[dt.date]:
    """Mon-Sun of the 2nd full week of each of the previous `months` calendar months, oldest first."""
    out = []
    y, m = today.year, today.month
    for _ in range(months):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out[:0] = _second_full_week(y, m)
    return out


def latest_week(today: dt.date, lag_days: int = 2) -> list[dt.date]:
    """The most recent full Mon-Sun week ending on or before today - lag_days."""
    last = today - dt.timedelta(days=lag_days)
    sunday = last - dt.timedelta(days=(last.weekday() + 1) % 7)
    return [sunday - dt.timedelta(days=6 - i) for i in range(7)]
