import datetime as dt

from routeatlas_pipeline.adsb.dates import backfill_dates, latest_week


def test_backfill_dates():
    days = backfill_dates(dt.date(2026, 12, 18))
    assert len(days) == 84
    assert days[0] == dt.date(2025, 12, 8) and days[6] == dt.date(2025, 12, 14)
    assert days[-1].year == 2026 and days[-1].month == 11
    for i in range(0, 84, 7):
        week = days[i:i + 7]
        assert [d.weekday() for d in week] == list(range(7))
        assert all((week[j + 1] - week[j]).days == 1 for j in range(6))


def test_latest_week():
    assert latest_week(dt.date(2026, 12, 18)) == [dt.date(2026, 12, 7) + dt.timedelta(days=i) for i in range(7)]
    assert latest_week(dt.date(2026, 12, 15), lag_days=2)[-1] == dt.date(2026, 12, 13)
    assert latest_week(dt.date(2026, 12, 14), lag_days=2)[-1] == dt.date(2026, 12, 6)
