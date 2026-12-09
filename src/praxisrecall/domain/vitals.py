"""
Rules for vital signs (US-09, GR-11, GR-29, table 6).

Height, weight and blood pressure are checked against plausibility
limits. The body mass index is derived and never stored. Values outside
the reference ranges are marked for the practice team; the diagnosis
remains with the doctors.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import ROUND_HALF_UP, Decimal

from praxisrecall.domain.patients import (
    MSG_DATE,
    MSG_FUTURE_DATE,
    MSG_REQUIRED,
    parse_date,
)

#: Plausibility limits of table 6.
HEIGHT_RANGE = (40, 250)
WEIGHT_RANGE = (2, 400)
SYSTOLIC_RANGE = (60, 260)
DIASTOLIC_RANGE = (30, 160)
#: Age from which the BMI is marked (WHO definition for adults).
ADULT_AGE = 18

MSG_NO_VALUE = "Bitte mindestens einen Messwert eingeben."
MSG_BLOOD_PRESSURE = "Bitte die Blutdruckwerte prüfen."
MSG_TIME = "Bitte eine gültige Uhrzeit im Format HH:MM eingeben."
MSG_FUTURE_TIME = "Die Uhrzeit darf nicht in der Zukunft liegen."

_NUMBER = re.compile(r"\d{1,3}(?:[.,]\d{1,2})?")
_INTEGER = re.compile(r"\d{1,3}")
_TIME = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")


def range_message(limits: tuple[int, int]) -> str:
    """
    Compose the message for a value outside its limits (table 6).

    input arguments:
    - limits: lowest and highest permitted value
    dependencies:
    - none
    output arguments:
    German message (str)
    """
    return f"Bitte einen Wert zwischen {limits[0]} und {limits[1]} eingeben."


def parse_decimal(text: str) -> Decimal | None:
    """
    Read a measured value; a decimal comma is allowed (table 6).

    input arguments:
    - text: value as entered, e.g. "81,5"
    dependencies:
    - none
    output arguments:
    The value, or None if the text is no number
    """
    stripped = text.strip()
    if not _NUMBER.fullmatch(stripped):
        return None
    return Decimal(stripped.replace(",", "."))


def parse_time(text: str) -> time | None:
    """
    Read a time of day in the format HH:MM.

    input arguments:
    - text: time as entered
    dependencies:
    - none
    output arguments:
    The time, or None if the text is no valid time
    """
    match = _TIME.fullmatch(text.strip())
    if match is None:
        return None
    return time(int(match.group(1)), int(match.group(2)))


@dataclass(frozen=True)
class VitalsData:
    """
    Checked measurement (US-09).

    attributes:
    - measured_at: local point in time of the measurement
    - height_cm: height in cm, or None
    - weight_kg: weight in kg, or None
    - systolic, diastolic: blood pressure in mmHg, or None
    """

    measured_at: datetime
    height_cm: float | None
    weight_kg: float | None
    systolic: int | None
    diastolic: int | None


def _measured_at(entered: dict, now: datetime, errors: dict):
    """
    Check day and time of a measurement (not in the future).

    A future day is reported at the date, a future time of today at the
    time of day.

    input arguments:
    - entered: form values measured_on and measured_time
    - now: current local point in time
    - errors: dictionary that receives messages per field
    dependencies:
    - parse_date, parse_time
    output arguments:
    Local point in time, or None if invalid
    """
    day_text = entered.get("measured_on", "")
    time_text = entered.get("measured_time", "")
    day = parse_date(day_text) if day_text.strip() else None
    moment = parse_time(time_text)
    if not day_text.strip():
        errors["measured_on"] = MSG_REQUIRED
    elif day is None:
        errors["measured_on"] = MSG_DATE
    if moment is None:
        errors["measured_time"] = MSG_TIME
    if day is None or moment is None:
        return None
    if day > now.date():
        errors["measured_on"] = MSG_FUTURE_DATE
        return None
    measured_at = datetime.combine(day, moment)
    if measured_at > now:
        errors["measured_time"] = MSG_FUTURE_TIME
        return None
    return measured_at


def _measure(entered: dict, field: str, limits, errors: dict):
    """
    Check one optional measured value against its limits.

    input arguments:
    - entered: form values
    - field: name of the field
    - limits: lowest and highest permitted value
    - errors: dictionary that receives messages per field
    dependencies:
    - parse_decimal, range_message
    output arguments:
    The value as float, or None if empty or invalid
    """
    text = entered.get(field, "").strip()
    if not text:
        return None
    value = parse_decimal(text)
    if value is None or not limits[0] <= value <= limits[1]:
        errors[field] = range_message(limits)
        return None
    return float(value)


def _blood_pressure(entered: dict, errors: dict) -> tuple:
    """
    Check the blood pressure: both values or none (table 6).

    input arguments:
    - entered: form values systolic and diastolic
    - errors: dictionary that receives messages per field
    dependencies:
    - none
    output arguments:
    Systolic and diastolic value, or (None, None)
    """
    texts = [
        entered.get(field, "").strip() for field in ("systolic", "diastolic")
    ]
    if not any(texts):
        return None, None
    if not all(_INTEGER.fullmatch(text) for text in texts):
        errors["systolic"] = MSG_BLOOD_PRESSURE
        return None, None
    systolic, diastolic = (int(text) for text in texts)
    plausible = (
        SYSTOLIC_RANGE[0] <= systolic <= SYSTOLIC_RANGE[1]
        and DIASTOLIC_RANGE[0] <= diastolic <= DIASTOLIC_RANGE[1]
        and systolic > diastolic
    )
    if not plausible:
        errors["systolic"] = MSG_BLOOD_PRESSURE
        return None, None
    return systolic, diastolic


def check_vitals(
    entered: dict[str, str], now: datetime
) -> tuple[VitalsData | None, dict[str, str]]:
    """
    Check a measurement against US-09 and table 6.

    input arguments:
    - entered: form values measured_on, measured_time, height_cm,
      weight_kg, systolic and diastolic
    - now: current local point in time
    dependencies:
    - _measured_at, _measure, _blood_pressure
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    measured_at = _measured_at(entered, now, errors)
    height = _measure(entered, "height_cm", HEIGHT_RANGE, errors)
    weight = _measure(entered, "weight_kg", WEIGHT_RANGE, errors)
    systolic, diastolic = _blood_pressure(entered, errors)
    values = ("height_cm", "weight_kg", "systolic", "diastolic")
    if not any(entered.get(field, "").strip() for field in values):
        errors["height_cm"] = MSG_NO_VALUE
    if errors:
        return None, errors
    return VitalsData(measured_at, height, weight, systolic, diastolic), {}


def body_mass_index(
    weight_kg: float | None, height_cm: float | None
) -> Decimal | None:
    """
    Compute the body mass index (GR-11).

    Weight in kg divided by the square of the height in m, rounded half
    up to one decimal place.

    input arguments:
    - weight_kg: measured weight, or None
    - height_cm: latest recorded height, or None
    dependencies:
    - none
    output arguments:
    BMI with one decimal place, or None without weight or height
    """
    if weight_kg is None or height_cm is None:
        return None
    height_m = Decimal(str(height_cm)) / 100
    value = Decimal(str(weight_kg)) / (height_m * height_m)
    return value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def bmi_flag(bmi: Decimal | None, age: int) -> str | None:
    """
    Mark a BMI outside the reference range of adults (GR-29, WHO).

    input arguments:
    - bmi: body mass index, or None
    - age: age in completed years on the day of measurement
    dependencies:
    - none
    output arguments:
    "Adipositas" from 30, "Übergewicht" from 25, otherwise None; no
    mark for minors
    """
    if bmi is None or age < ADULT_AGE:
        return None
    if bmi >= 30:
        return "Adipositas"
    if bmi >= 25:
        return "Übergewicht"
    return None


def blood_pressure_flag(
    systolic: int | None, diastolic: int | None
) -> str | None:
    """
    Mark a blood pressure outside the reference range (GR-29, ESH).

    input arguments:
    - systolic, diastolic: blood pressure in mmHg, or None
    dependencies:
    - none
    output arguments:
    "Erhöht" from 140 and/or 90, "Hochnormal" from 130 and/or 85,
    otherwise None (short texts begin with a capital letter, Ä-10)
    """
    if systolic is None or diastolic is None:
        return None
    if systolic >= 140 or diastolic >= 90:
        return "Erhöht"
    if systolic >= 130 or diastolic >= 85:
        return "Hochnormal"
    return None


def latest_height(
    measurements: list[tuple[datetime, float | None]], moment: datetime
) -> float | None:
    """
    Find the latest recorded height up to a point in time (GR-11).

    input arguments:
    - measurements: pairs of point in time and height (or None)
    - moment: point in time of the measurement with the weight
    dependencies:
    - none
    output arguments:
    The latest height recorded at or before the moment, or None
    """
    heights = [
        (measured_at, height)
        for measured_at, height in measurements
        if height is not None and measured_at <= moment
    ]
    return max(heights)[1] if heights else None


def age_at(birth_date: date, day: date) -> int:
    """
    Compute the age on the day of a measurement.

    input arguments:
    - birth_date: date of birth
    - day: day of the measurement
    dependencies:
    - none
    output arguments:
    Completed years of life (int)
    """
    had_birthday = (day.month, day.day) >= (birth_date.month, birth_date.day)
    return day.year - birth_date.year - (0 if had_birthday else 1)
