"""Tests of the rules for risk factors (US-24, GR-38, GR-39, Ä-37)."""

from datetime import date
from decimal import Decimal

import pytest

from praxisrecall.domain.patients import MSG_FUTURE_DATE, MSG_REQUIRED
from praxisrecall.domain.risk_factors import (
    MSG_BEFORE_BIRTH,
    MSG_NEVER_TAKEN,
    MSG_SINCE,
    MSG_SINCE_REQUIRED,
    MSG_SINCE_TAKEN,
    Period,
    RiskKind,
    check_risk_factor,
    course,
    pack_years,
    parse_since,
    period_text,
    since_last_day,
    since_start,
    since_text,
    status_text,
)

TODAY = date(2026, 12, 14)
BORN = date(1980, 6, 15)


def check(amount, since, kind=RiskKind.SMOKING, taken=()):
    """Check an entry of a person born in June 1980."""
    return check_risk_factor(kind, amount, since, TODAY, BORN, taken)


@pytest.mark.parametrize(
    ("entered", "stored"),
    [
        ("2005", "2005"),
        (" 03.2020 ", "2020-03"),
        ("3.2020", "2020-03"),
        ("12.06.2024", "2024-06-12"),
        ("1.6.2024", "2024-06-01"),
    ],
)
def test_beginning_as_year_month_or_day(entered, stored):
    """The beginning keeps the precision that was entered (AE-39)."""
    assert parse_since(entered) == stored


@pytest.mark.parametrize(
    "entered", ["", "13.2020", "31.02.2024", "2020-03", "seit 2005", "0000"]
)
def test_other_beginnings_are_rejected(entered):
    """Anything but year, month or day is no beginning."""
    assert parse_since(entered) is None


def test_first_and_last_day_and_display_of_a_beginning():
    """A year or month counts from its first day (GR-39)."""
    assert since_start("2005") == date(2005, 1, 1)
    assert since_last_day("2005") == date(2005, 12, 31)
    assert since_start("2024-02") == date(2024, 2, 1)
    assert since_last_day("2024-02") == date(2024, 2, 29)
    assert since_last_day("2025-12") == date(2025, 12, 31)
    assert since_last_day("2024-06-12") == date(2024, 6, 12)
    assert [since_text(s) for s in ("2005", "2020-03", "2024-06-12")] == [
        "2005",
        "03.2020",
        "12.06.2024",
    ]
    assert since_text(None) == ""


def test_kinds_name_their_units():
    """Smoking in cigarettes per day, alcohol in glasses per week."""
    assert RiskKind.SMOKING.label == "Rauchen"
    assert RiskKind.ALCOHOL.label == "Alkohol"
    assert RiskKind.SMOKING.quantity(10) == "10 Zigaretten pro Tag"
    assert RiskKind.SMOKING.quantity(1) == "1 Zigarette pro Tag"
    assert RiskKind.ALCOHOL.quantity(7) == "7 Standardgläser pro Woche"
    assert RiskKind.ALCOHOL.quantity(1) == "1 Standardglas pro Woche"
    assert [kind.slug for kind in RiskKind] == ["rauchen", "alkohol"]


def test_valid_entries():
    """Amount with beginning, or the amount 0 without one."""
    data, errors = check("15", "1998")
    assert errors == {}
    assert (data.kind, data.amount, data.since) == (
        RiskKind.SMOKING,
        15,
        "1998",
    )
    data, errors = check("0", "")
    assert errors == {}
    assert (data.amount, data.since) == (0, None)
    data, _ = check("200", "12.2026", RiskKind.ALCOHOL)
    assert (data.amount, data.since) == (200, "2026-12")


@pytest.mark.parametrize(
    ("amount", "kind", "message"),
    [
        ("", RiskKind.SMOKING, MSG_REQUIRED),
        (
            "101",
            RiskKind.SMOKING,
            "Bitte einen Wert zwischen 0 und 100 eingeben.",
        ),
        (
            "-1",
            RiskKind.SMOKING,
            "Bitte einen Wert zwischen 0 und 100 eingeben.",
        ),
        (
            "2,5",
            RiskKind.SMOKING,
            "Bitte einen Wert zwischen 0 und 100 eingeben.",
        ),
        (
            "201",
            RiskKind.ALCOHOL,
            "Bitte einen Wert zwischen 0 und 200 eingeben.",
        ),
    ],
)
def test_amount_is_a_whole_number_within_the_limits(amount, kind, message):
    """Table 6: 0 to 100 cigarettes per day, 0 to 200 glasses per week."""
    assert check(amount, "2005", kind) == (None, {"amount": message})


@pytest.mark.parametrize(
    ("since", "message"),
    [
        ("", MSG_SINCE_REQUIRED),
        ("05/2020", MSG_SINCE),
        ("2027", MSG_FUTURE_DATE),
        ("01.2027", MSG_FUTURE_DATE),
        ("15.12.2026", MSG_FUTURE_DATE),
        ("1979", MSG_BEFORE_BIRTH),
        ("05.1980", MSG_BEFORE_BIRTH),
        ("14.06.1980", MSG_BEFORE_BIRTH),
    ],
)
def test_beginning_of_an_amount(since, message):
    """Required above 0, not in the future and not before birth."""
    assert check("10", since) == (None, {"since": message})


def test_beginning_of_the_current_year_month_or_day_and_of_birth():
    """The running period and the year or month of birth are allowed."""
    for since in ("2026", "12.2026", "14.12.2026", "1980", "06.1980"):
        assert check("10", since)[1] == {}, since


def test_one_entry_per_beginning():
    """GR-38: two entries of a kind never start on the same day."""
    assert check("10", "01.2020", taken=["2020"]) == (
        None,
        {"since": MSG_SINCE_TAKEN},
    )
    assert check("0", "", taken=[None, "2020"]) == (
        None,
        {"since": MSG_NEVER_TAKEN},
    )
    assert check("10", "02.2020", taken=["2020", None])[1] == {}


def test_course_orders_the_entries_and_ends_each_with_the_next():
    """GR-38: an entry applies until the beginning of the next one."""
    periods = course(
        [(3, 0, "2024-06", 1), (1, 0, None, 1), (2, 20, "2001", 2)]
    )
    assert [(p.id, p.since, p.until) for p in periods] == [
        (1, None, "2001"),
        (2, "2001", "2024-06"),
        (3, "2024-06", None),
    ]
    assert [period_text(p) for p in periods] == [
        "bis 2001",
        "2001 bis 06.2024",
        "seit 06.2024",
    ]
    assert period_text(Period(9, 0, None, None, 1)) == "seit Geburt"


def test_pack_years_sum_all_periods_with_cigarettes():
    """GR-39: cigarettes per day / 20 x years, until today."""
    periods = course([(1, 0, None, 1), (2, 20, "2000", 1), (3, 10, "2010", 1)])
    # 10 years with one pack, then 16.95 years with half a pack.
    assert pack_years(periods, BORN, TODAY) == Decimal("18.5")
    stopped = course([(1, 20, "2000", 1), (2, 0, "2010", 1)])
    assert pack_years(stopped, BORN, TODAY) == Decimal("10.0")


def test_pack_years_need_a_period_with_cigarettes():
    """Without any cigarettes there are no pack years."""
    assert pack_years([], BORN, TODAY) is None
    assert pack_years(course([(1, 0, None, 1)]), BORN, TODAY) is None


def test_pack_years_never_count_before_birth():
    """A beginning in the year of birth counts from the birthday."""
    periods = course([(1, 20, "1980", 1), (2, 0, "1981", 1)])
    assert pack_years(periods, BORN, TODAY) == Decimal("0.5")


def test_status_of_a_risk_factor():
    """The current entry decides the state shown in the record."""
    smoking, alcohol = RiskKind.SMOKING, RiskKind.ALCOHOL
    assert status_text(smoking, []) == "nicht erfasst"
    assert (
        status_text(smoking, course([(1, 10, "2020-03", 1)]))
        == "10 Zigaretten pro Tag seit 03.2020"
    )
    assert (
        status_text(smoking, course([(1, 1, "2020", 1)]))
        == "1 Zigarette pro Tag seit 2020"
    )
    assert (
        status_text(smoking, course([(1, 20, "2001", 1), (2, 0, "2024", 1)]))
        == "rauchfrei seit 2024"
    )
    assert status_text(smoking, course([(1, 0, None, 1)])) == "nie geraucht"
    assert (
        status_text(alcohol, course([(1, 0, None, 1)]))
        == "trinkt keinen Alkohol"
    )
    assert (
        status_text(alcohol, course([(1, 0, "2019-05-01", 1)]))
        == "kein Alkohol seit 01.05.2019"
    )
