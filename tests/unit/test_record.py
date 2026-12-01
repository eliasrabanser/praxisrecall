"""Tests of the record rules (US-06 to US-08, GR-09, GR-10, GR-32)."""

from datetime import date

import pytest

from praxisrecall.domain.patients import (
    MSG_DATE,
    MSG_FUTURE_DATE,
    MSG_REQUIRED,
)
from praxisrecall.domain.record import (
    MSG_CLOSED_BEFORE,
    MSG_EXTERNAL,
    MSG_ICD10,
    MSG_MEDICATION_DATES,
    MSG_NONE_KNOWN_AS_TRIGGER,
    DiagnosisKind,
    check_allergy,
    check_diagnosis,
    check_end_date,
    check_medication,
    is_current_medication,
)

TODAY = date(2026, 12, 1)
DOCTOR = 7
MEDICATION = {
    "substance": "Metformin",
    "dosage": "1000 mg",
    "schedule": "1-0-1",
    "start_date": "01.03.2019",
    "end_date": "",
    "prescribed_by": str(DOCTOR),
    "external_source": "",
}


def test_valid_diagnosis_is_normalized():
    """The ICD-10 code is stored in upper case (US-06)."""
    data, errors = check_diagnosis(
        "e11.9", "Diabetes mellitus Typ 2", "chronic", "03.03.2019", TODAY
    )
    assert errors == {}
    assert data.icd10_code == "E11.9"
    assert data.kind is DiagnosisKind.CHRONIC


@pytest.mark.parametrize("code", ["E1", "E119", "11.9", "E11.123", "EE1"])
def test_invalid_icd10_codes_are_rejected(code):
    """The ICD-10 code is checked for a valid format (US-06 AK 1)."""
    _, errors = check_diagnosis(code, "Test", "acute", "01.12.2026", TODAY)
    assert errors == {"icd10_code": MSG_ICD10}


def test_diagnosis_needs_all_fields_and_a_past_date():
    """All fields are mandatory, the date is not in the future."""
    _, errors = check_diagnosis("", "", "", "", TODAY)
    assert set(errors.values()) == {MSG_REQUIRED}
    _, errors = check_diagnosis(
        "I10", "Hypertonie", "chronic", "02.12.2026", TODAY
    )
    assert errors == {"diagnosed_on": MSG_FUTURE_DATE}


def test_end_dates_follow_the_start():
    """Closing and lifting dates lie between start and today (GR-09)."""
    start = date(2026, 11, 1)
    assert check_end_date("15.11.2026", TODAY, start, "x") == (
        date(2026, 11, 15),
        None,
    )
    assert check_end_date("31.10.2026", TODAY, start, MSG_CLOSED_BEFORE) == (
        None,
        MSG_CLOSED_BEFORE,
    )
    assert check_end_date("02.12.2026", TODAY, start, "x") == (
        None,
        MSG_FUTURE_DATE,
    )
    assert check_end_date("1.12.26", TODAY, start, "x") == (None, MSG_DATE)


def test_allergy_trigger_rules():
    """Triggers are mandatory, "keine bekannt" has its own action."""
    data, errors = check_allergy(" Penicillin ", "")
    assert errors == {}
    assert data.trigger == "Penicillin"
    assert data.reaction is None
    _, errors = check_allergy("Keine bekannt", "")
    assert errors == {"trigger": MSG_NONE_KNOWN_AS_TRIGGER}


def test_valid_medication_of_a_practice_doctor():
    """A medication of a practice doctor needs no external place."""
    data, errors = check_medication(MEDICATION, TODAY, {DOCTOR})
    assert errors == {}
    assert data.prescribed_by_id == DOCTOR
    assert data.external_source is None


def test_external_prescription_needs_the_place():
    """Without a practice doctor the external place is required (GR-32)."""
    entered = {**MEDICATION, "prescribed_by": ""}
    _, errors = check_medication(entered, TODAY, {DOCTOR})
    assert errors == {"external_source": MSG_EXTERNAL}
    entered["external_source"] = "Klinik am See"
    data, errors = check_medication(entered, TODAY, {DOCTOR})
    assert errors == {}
    assert data.external_source == "Klinik am See"


def test_unknown_prescriber_counts_as_external():
    """Only active doctors can be chosen as prescribers."""
    entered = {**MEDICATION, "prescribed_by": "999"}
    _, errors = check_medication(entered, TODAY, {DOCTOR})
    assert errors == {"external_source": MSG_EXTERNAL}


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        ("02.12.2026", "", MSG_MEDICATION_DATES),
        ("01.11.2026", "31.10.2026", MSG_MEDICATION_DATES),
        ("1.11.2026", "", MSG_DATE),
    ],
)
def test_medication_dates(start, end, message):
    """Start not in the future, end not before start (GR-10)."""
    entered = {**MEDICATION, "start_date": start, "end_date": end}
    _, errors = check_medication(entered, TODAY, {DOCTOR})
    assert errors == {"start_date": message}


def test_current_medication():
    """Medications ending today or earlier are in the history."""
    assert is_current_medication(None, TODAY)
    assert is_current_medication(date(2026, 12, 2), TODAY)
    assert not is_current_medication(TODAY, TODAY)
    assert not is_current_medication(date(2026, 11, 30), TODAY)
