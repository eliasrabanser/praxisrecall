"""Tests of the time functions (UTC storage, local display)."""

from datetime import date, datetime

from praxisrecall.domain.clock import local_day_start, to_local


def test_local_day_start_is_local_midnight():
    """The start of a local day converts back to local midnight."""
    start = local_day_start(date(2026, 12, 1))
    assert to_local(start).replace(tzinfo=None) == datetime(2026, 12, 1)
