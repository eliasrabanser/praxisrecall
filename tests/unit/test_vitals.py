"""Tests of the vital sign rules (US-09, GR-11, GR-29, table 6)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from praxisrecall.domain.patients import MSG_FUTURE_DATE
from praxisrecall.domain.vitals import (
    MSG_BLOOD_PRESSURE,
    MSG_FUTURE_TIME,
    MSG_NO_VALUE,
    MSG_TIME,
    blood_pressure_flag,
    bmi_flag,
    body_mass_index,
    check_vitals,
    latest_height,
    range_message,
)

NOW = datetime(2026, 12, 1, 9, 30)
BASE = {"measured_on": "01.12.2026", "measured_time": "09:15"}


def entered(**values):
    """Return form values of a measurement."""
    return {**BASE, **values}


def test_valid_measurement_with_decimal_comma():
    """A decimal comma is allowed (table 6)."""
    data, errors = check_vitals(
        entered(
            height_cm="168", weight_kg="81,5", systolic="138", diastolic="86"
        ),
        NOW,
    )
    assert errors == {}
    assert data.weight_kg == 81.5
    assert data.measured_at == datetime(2026, 12, 1, 9, 15)


def test_at_least_one_value_is_required():
    """Each measurement holds at least one value (US-09 AK 1)."""
    _, errors = check_vitals(entered(), NOW)
    assert errors == {"height_cm": MSG_NO_VALUE}


@pytest.mark.parametrize(
    ("field", "value", "limits"),
    [
        ("height_cm", "39", (40, 250)),
        ("height_cm", "251", (40, 250)),
        ("weight_kg", "1,9", (2, 400)),
        ("weight_kg", "abc", (2, 400)),
    ],
)
def test_plausibility_limits(field, value, limits):
    """Obvious typing errors are rejected (US-09 AK 3)."""
    _, errors = check_vitals(entered(**{field: value}), NOW)
    assert errors == {field: range_message(limits)}


@pytest.mark.parametrize(
    ("systolic", "diastolic"),
    [("140", ""), ("", "90"), ("59", "40"), ("120", "29"), ("80", "90")],
)
def test_blood_pressure_needs_both_plausible_values(systolic, diastolic):
    """Both values together, systolic above diastolic (table 6)."""
    _, errors = check_vitals(
        entered(systolic=systolic, diastolic=diastolic), NOW
    )
    assert errors == {"systolic": MSG_BLOOD_PRESSURE}


def test_measurement_is_not_in_the_future():
    """A measurement lies in the past (table 6)."""
    _, errors = check_vitals(
        entered(measured_on="02.12.2026", weight_kg="80"), NOW
    )
    assert errors == {"measured_on": MSG_FUTURE_DATE}
    _, errors = check_vitals(
        entered(measured_time="25:00", weight_kg="80"), NOW
    )
    assert errors == {"measured_time": MSG_TIME}


def test_later_time_of_today_is_reported_at_the_time():
    """Today is a valid day; only the time lies in the future."""
    _, errors = check_vitals(
        entered(measured_time="10:00", weight_kg="80"), NOW
    )
    assert errors == {"measured_time": MSG_FUTURE_TIME}


def test_body_mass_index_is_rounded_half_up():
    """BMI = kg / m², one decimal place (GR-11)."""
    assert body_mass_index(81.5, 168) == Decimal("28.9")
    assert body_mass_index(72.25, 170) == Decimal("25.0")
    assert body_mass_index(80, None) is None
    assert body_mass_index(None, 170) is None


def test_bmi_uses_the_latest_height():
    """The latest height up to the measurement is used (GR-11)."""
    heights = [
        (datetime(2024, 1, 1), 165.0),
        (datetime(2025, 1, 1), None),
        (datetime(2026, 1, 1), 168.0),
    ]
    assert latest_height(heights, datetime(2025, 6, 1)) == 165.0
    assert latest_height(heights, datetime(2026, 6, 1)) == 168.0
    assert latest_height(heights, datetime(2023, 6, 1)) is None


@pytest.mark.parametrize(
    ("bmi", "age", "flag"),
    [
        ("24.9", 40, None),
        ("25.0", 40, "Übergewicht"),
        ("29.9", 40, "Übergewicht"),
        ("30.0", 40, "Adipositas"),
        ("31.0", 17, None),
    ],
)
def test_bmi_marks_follow_who(bmi, age, flag):
    """WHO limits for adults; no mark for minors (GR-29)."""
    assert bmi_flag(Decimal(bmi), age) == flag


@pytest.mark.parametrize(
    ("systolic", "diastolic", "flag"),
    [
        (129, 84, None),
        (130, 80, "Hochnormal"),
        (120, 85, "Hochnormal"),
        (139, 89, "Hochnormal"),
        (140, 80, "Erhöht"),
        (120, 90, "Erhöht"),
    ],
)
def test_blood_pressure_marks_follow_esh(systolic, diastolic, flag):
    """ESH classification (GR-29, Mancia et al., 2023)."""
    assert blood_pressure_flag(systolic, diastolic) == flag


def test_age_on_the_day_of_measurement():
    """Minors are judged by their age on the day of measurement."""
    from praxisrecall.domain.vitals import age_at

    assert age_at(date(2008, 12, 2), date(2026, 12, 1)) == 17
    assert age_at(date(2008, 12, 1), date(2026, 12, 1)) == 18


def test_latest_value_of_every_vital_sign():
    """Each vital sign takes its latest available value (Ä-15)."""
    from praxisrecall.services.vitals_service import VitalView, latest_vitals

    def view(day, **values):
        defaults = {
            "height_cm": None,
            "weight_kg": None,
            "systolic": None,
            "diastolic": None,
            "bmi": None,
        }
        return VitalView(
            id=day,
            measured_at=datetime(2026, 11, day),
            bmi_flag=None,
            pressure_flag=None,
            version=1,
            **{**defaults, **values},
        )

    newest_first = [
        view(30, weight_kg=70.0, bmi=Decimal("24.8")),
        view(20, systolic=138, diastolic=86),
        view(10, height_cm=168.0, weight_kg=81.5, bmi=Decimal("28.9")),
    ]
    latest = latest_vitals(newest_first)
    assert latest.height.measured_at.day == 10
    assert latest.weight.measured_at.day == 30
    assert latest.bmi.bmi == Decimal("24.8")
    assert latest.blood_pressure.measured_at.day == 20
    assert latest_vitals([]).empty
