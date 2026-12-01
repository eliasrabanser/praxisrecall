"""Tests of the master data rules (US-02, GR-01 to GR-05, table 6)."""

from datetime import date

import pytest

from praxisrecall.domain.patients import (
    MSG_BIRTH_DATE,
    MSG_DATE,
    MSG_EMAIL,
    MSG_FUTURE_DATE,
    MSG_INSURANCE_NUMBER,
    MSG_PHONE,
    MSG_REQUIRED,
    MSG_REVOCATION_BEFORE_GRANT,
    PatientInput,
    age_on,
    check_consent_date,
    check_patient,
    is_valid_name,
    name_sort_key,
    parse_date,
    search_key,
)

TODAY = date(2026, 12, 1)
VALID = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "a123456789",
}


def entered(**changes):
    """Return valid master data with some fields changed."""
    return PatientInput(**{**VALID, **changes})


def test_valid_master_data_are_accepted():
    """Valid data are checked and normalized."""
    data, errors = check_patient(entered(), TODAY)
    assert errors == {}
    assert data.birth_date == date(1968, 4, 12)
    assert data.insurance_number == "A123456789"
    assert data.address is None


def test_mandatory_fields_are_reported_per_field():
    """All mandatory fields of GR-01 are reported."""
    _, errors = check_patient(PatientInput("", "", "", "", "", ""), TODAY)
    assert set(errors) == {
        "first_name",
        "last_name",
        "birth_date",
        "sex",
        "insurance_type",
        "insurance_number",
    }
    assert set(errors.values()) == {MSG_REQUIRED}


@pytest.mark.parametrize(
    "name", ["Anna-Lena", "O'Brien", "Müller-Lüdenscheidt", "Jean Luc", "Zoë"]
)
def test_valid_names(name):
    """Letters, spaces, hyphens and apostrophes are allowed."""
    assert is_valid_name(name)


@pytest.mark.parametrize("name", ["R2D2", "Anna!", "x" * 61, "-", "'"])
def test_invalid_names(name):
    """Digits, other characters and long names are rejected."""
    assert not is_valid_name(name)


def test_age_counts_completed_years():
    """The age is computed in completed years (GR-03)."""
    assert age_on(date(1968, 4, 12), date(2026, 4, 11)) == 57
    assert age_on(date(1968, 4, 12), date(2026, 4, 12)) == 58
    assert age_on(date(2000, 2, 29), date(2026, 2, 28)) == 25
    assert age_on(date(2000, 2, 29), date(2026, 3, 1)) == 26


@pytest.mark.parametrize(
    "text", ["2026-12-01", "1.4.1968", "31.02.2020", "12.13.1968", ""]
)
def test_invalid_dates_are_rejected(text):
    """Only real dates in the format TT.MM.JJJJ are read."""
    assert parse_date(text) is None


def test_birth_date_lies_within_120_years():
    """The date of birth is not in the future, at most 120 years ago."""
    for text in ("02.12.2026", "30.11.1906"):
        _, errors = check_patient(entered(birth_date=text), TODAY)
        assert errors == {"birth_date": MSG_BIRTH_DATE}
    for text in ("01.12.2026", "01.12.1906"):
        _, errors = check_patient(entered(birth_date=text), TODAY)
        assert errors == {}


@pytest.mark.parametrize(
    ("kind", "number", "valid"),
    [
        ("statutory", "A123456789", True),
        ("statutory", "A12345678", False),
        ("statutory", "1234567890", False),
        ("private", "PKV-4711", True),
        ("private", "x" * 21, False),
    ],
)
def test_insurance_number_format(kind, number, valid):
    """Statutory and private insurance numbers follow table 6."""
    _, errors = check_patient(
        entered(insurance_type=kind, insurance_number=number), TODAY
    )
    if valid:
        assert errors == {}
    else:
        assert errors == {"insurance_number": MSG_INSURANCE_NUMBER}


def test_contact_details_are_checked():
    """Telephone and e-mail follow table 6 when they are given."""
    _, errors = check_patient(entered(phone="12", email="kein-at"), TODAY)
    assert errors == {"phone": MSG_PHONE, "email": MSG_EMAIL}
    _, errors = check_patient(
        entered(phone="+49 151 2345678", email="anna.berger@example.org"),
        TODAY,
    )
    assert errors == {}


def test_search_key_folds_case_and_umlauts():
    """The search ignores upper and lower case including umlauts."""
    assert search_key("  MÜLLER  Anna ") == "müller anna"
    assert search_key("Straße") == "strasse"


def test_consent_dates():
    """Consent dates are real, not in the future, revocations later."""
    assert check_consent_date("01.12.2026", TODAY) == (TODAY, None)
    assert check_consent_date("02.12.2026", TODAY) == (None, MSG_FUTURE_DATE)
    assert check_consent_date("1.12.26", TODAY) == (None, MSG_DATE)
    assert check_consent_date("", TODAY) == (None, MSG_REQUIRED)
    granted = date(2026, 11, 15)
    assert check_consent_date("01.11.2026", TODAY, granted) == (
        None,
        MSG_REVOCATION_BEFORE_GRANT,
    )


def test_names_are_ordered_as_in_name_lists():
    """Umlauts count as ae, oe and ue (DIN 5007, variant 2; AE-22)."""
    names = ["Zander", "Ostermann", "Öztürk", "Muster", "Müller", "mueller"]
    ordered = sorted(names, key=name_sort_key)
    assert ordered == [
        "Müller",
        "mueller",
        "Muster",
        "Öztürk",
        "Ostermann",
        "Zander",
    ]
    assert name_sort_key("Weiß") == name_sort_key("Weiss")
