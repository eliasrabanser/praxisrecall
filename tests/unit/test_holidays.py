"""Unit tests for the public holidays of the test data (US-21)."""

from datetime import date

import pytest

from praxisrecall.services.testdata_service import (
    easter_sunday,
    public_holidays,
)


@pytest.mark.parametrize(
    ("year", "expected"),
    [
        (2024, date(2024, 3, 31)),
        (2025, date(2025, 4, 20)),
        (2026, date(2026, 4, 5)),
        (2027, date(2027, 3, 28)),
        (2038, date(2038, 4, 25)),
        (2285, date(2285, 3, 22)),
    ],
)
def test_easter_sunday(year, expected):
    """Known Easter Sundays, including the latest and the earliest."""
    assert easter_sunday(year) == expected


def test_public_holidays_in_berlin():
    """Ten holidays per year; the movable ones follow Easter."""
    assert public_holidays(2027) == {
        date(2027, 1, 1),
        date(2027, 3, 8),
        date(2027, 3, 26),
        date(2027, 3, 29),
        date(2027, 5, 1),
        date(2027, 5, 6),
        date(2027, 5, 17),
        date(2027, 10, 3),
        date(2027, 12, 25),
        date(2027, 12, 26),
    }
    assert date(2026, 4, 3) in public_holidays(2026)
    assert date(2026, 12, 24) not in public_holidays(2026)
