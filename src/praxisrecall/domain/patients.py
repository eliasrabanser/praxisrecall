"""
Rules for patient master data and consents (US-02, US-03, GR-01 to GR-05).

The rules follow table 6 of the specification. Dates are entered in the
format TT.MM.JJJJ. The age is always computed and never stored (GR-03).
"""

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from praxisrecall.domain.accounts import MAX_TEXT_LENGTH


class Sex(StrEnum):
    """Sex of a person (enumeration Geschlecht, table 2)."""

    FEMALE = "female"
    MALE = "male"
    DIVERSE = "diverse"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            Sex.FEMALE: "weiblich",
            Sex.MALE: "männlich",
            Sex.DIVERSE: "divers",
        }[self]


class InsuranceType(StrEnum):
    """Kind of health insurance (enumeration Versicherungsart, table 2)."""

    STATUTORY = "statutory"
    PRIVATE = "private"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            InsuranceType.STATUTORY: "gesetzlich",
            InsuranceType.PRIVATE: "privat",
        }[self]


class ContactChannel(StrEnum):
    """Channel of a consent to be contacted (Kontaktkanal, table 2)."""

    EMAIL = "email"
    SMS = "sms"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {ContactChannel.EMAIL: "E-Mail", ContactChannel.SMS: "SMS"}[
            self
        ]


#: Limits of table 6.
MAX_NAME_LENGTH = 60
MAX_AGE_YEARS = 120
MAX_PRIVATE_NUMBER_LENGTH = 20

#: Messages of table 6 (and of GR-05 and the consent dates).
MSG_REQUIRED = "Bitte dieses Feld ausfüllen."
MSG_NAME = "Bitte einen gültigen Namen eingeben."
MSG_BIRTH_DATE = "Bitte ein gültiges Geburtsdatum eingeben."
MSG_INSURANCE_NUMBER = (
    "Gesetzlich: ein Buchstabe und neun Ziffern, z. B. A123456789; "
    "privat: 1–20 Zeichen."
)
MSG_INSURANCE_TAKEN = "Diese Versichertennummer ist bereits vergeben."
MSG_EMAIL = "Bitte eine gültige E-Mail-Adresse eingeben."
MSG_PHONE = "Bitte eine gültige Telefonnummer eingeben."
MSG_TEXT_LENGTH = "Bitte höchstens 200 Zeichen eingeben."
MSG_DATE = "Bitte ein gültiges Datum im Format TT.MM.JJJJ eingeben."
MSG_FUTURE_DATE = "Das Datum darf nicht in der Zukunft liegen."
MSG_REVOCATION_BEFORE_GRANT = (
    "Der Widerruf darf nicht vor der Einwilligung liegen."
)

_DATE_PATTERN = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_STATUTORY_PATTERN = re.compile(r"[A-Z][0-9]{9}")
_PHONE_PATTERN = re.compile(r"[0-9 +\-/]{6,20}")
_EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")
_NAME_SEPARATORS = " -'’"


def parse_date(text: str) -> date | None:
    """
    Read a date in the format TT.MM.JJJJ.

    input arguments:
    - text: date as entered
    dependencies:
    - none
    output arguments:
    The date, or None if the text is no valid date
    """
    match = _DATE_PATTERN.fullmatch(text.strip())
    if match is None:
        return None
    day, month, year = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def age_on(birth_date: date, day: date) -> int:
    """
    Compute the age in completed years on a given day (GR-03).

    input arguments:
    - birth_date: date of birth
    - day: reference day, normally today
    dependencies:
    - none
    output arguments:
    Completed years of life (int)
    """
    had_birthday = (day.month, day.day) >= (birth_date.month, birth_date.day)
    return day.year - birth_date.year - (0 if had_birthday else 1)


def _years_before(day: date, years: int) -> date:
    """
    Return the same calendar day a number of years earlier.

    input arguments:
    - day: starting day
    - years: number of years
    dependencies:
    - none
    output arguments:
    The earlier day; 29 February becomes 28 February if necessary
    """
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def is_valid_name(name: str) -> bool:
    """
    Check a first or last name (table 6).

    input arguments:
    - name: name without surrounding spaces
    dependencies:
    - none
    output arguments:
    True for 1 to 60 letters, spaces, hyphens and apostrophes
    """
    return (
        0 < len(name) <= MAX_NAME_LENGTH
        and any(char.isalpha() for char in name)
        and all(char.isalpha() or char in _NAME_SEPARATORS for char in name)
    )


def normalize_insurance_number(
    number: str, insurance_type: InsuranceType | None
) -> str:
    """
    Normalize an insurance number before checking and storing it.

    input arguments:
    - number: insurance number as entered
    - insurance_type: selected kind of insurance, or None
    dependencies:
    - none
    output arguments:
    Number without surrounding spaces; statutory numbers in upper case
    """
    stripped = number.strip()
    if insurance_type is InsuranceType.STATUTORY:
        return stripped.upper()
    return stripped


def is_valid_insurance_number(
    number: str, insurance_type: InsuranceType
) -> bool:
    """
    Check the format of an insurance number (table 6).

    input arguments:
    - number: normalized insurance number
    - insurance_type: kind of insurance
    dependencies:
    - none
    output arguments:
    True for one letter and nine digits (statutory) or 1 to 20
    characters (private)
    """
    if insurance_type is InsuranceType.STATUTORY:
        return _STATUTORY_PATTERN.fullmatch(number) is not None
    return 1 <= len(number) <= MAX_PRIVATE_NUMBER_LENGTH


def search_key(text: str) -> str:
    """
    Normalize text for the patient search (US-04).

    Case folding ignores upper and lower case including umlauts and
    turns "ß" into "ss".

    input arguments:
    - text: name or search term
    dependencies:
    - none
    output arguments:
    Folded text with single spaces (str)
    """
    return " ".join(text.casefold().split())


#: Umlauts as in name lists according to DIN 5007, variant 2.
_NAME_ORDER = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})


def name_sort_key(text: str) -> str:
    """
    Turn a name into its key for alphabetical lists (AE-22).

    Name lists follow DIN 5007, variant 2: "ä", "ö" and "ü" count as
    "ae", "oe" and "ue", "ß" as "ss"; upper and lower case do not
    matter.

    input arguments:
    - text: name, e.g. "Müller Jürgen"
    dependencies:
    - none
    output arguments:
    Sort key, e.g. "mueller juergen"
    """
    return text.casefold().translate(_NAME_ORDER)


def compare_names(left: str, right: str) -> int:
    """
    Compare two names in alphabetical order (SQLite collation).

    input arguments:
    - left, right: names to compare
    dependencies:
    - name_sort_key
    output arguments:
    Negative, zero or positive like a classic comparison function
    """
    first, second = name_sort_key(left), name_sort_key(right)
    return (first > second) - (first < second)


@dataclass(frozen=True)
class PatientInput:
    """
    Master data as entered in dialog D10 or D05, all fields as text.

    attributes:
    - first_name, last_name: names
    - birth_date: date of birth in the format TT.MM.JJJJ
    - sex, insurance_type: stored values of the enumerations
    - insurance_number: insurance number
    - address, phone, email, emergency_contact: optional details
    """

    first_name: str
    last_name: str
    birth_date: str
    sex: str
    insurance_type: str
    insurance_number: str
    address: str = ""
    phone: str = ""
    email: str = ""
    emergency_contact: str = ""


@dataclass(frozen=True)
class PatientData:
    """
    Checked master data, ready to be stored.

    attributes:
    - first_name, last_name: names
    - birth_date: date of birth
    - sex: sex
    - insurance_type: kind of insurance
    - insurance_number: normalized insurance number
    - address, phone, email, emergency_contact: details or None
    """

    first_name: str
    last_name: str
    birth_date: date
    sex: Sex
    insurance_type: InsuranceType
    insurance_number: str
    address: str | None
    phone: str | None
    email: str | None
    emergency_contact: str | None


def _choice(enum_type, value: str):
    """
    Read the selected value of an enumeration.

    input arguments:
    - enum_type: enumeration class
    - value: submitted value
    dependencies:
    - none
    output arguments:
    The member, or None if nothing valid was selected
    """
    try:
        return enum_type(value)
    except ValueError:
        return None


def _check_names(entered: PatientInput, errors: dict) -> tuple[str, str]:
    """
    Check first and last name (GR-01, table 6).

    input arguments:
    - entered: master data as entered
    - errors: dictionary that receives messages per field
    dependencies:
    - is_valid_name
    output arguments:
    First and last name without surrounding spaces
    """
    names = (entered.first_name.strip(), entered.last_name.strip())
    for field, name in zip(("first_name", "last_name"), names, strict=True):
        if not name:
            errors[field] = MSG_REQUIRED
        elif not is_valid_name(name):
            errors[field] = MSG_NAME
    return names


def _check_birth_date(text: str, today: date, errors: dict) -> date | None:
    """
    Check the date of birth (GR-01, GR-02).

    input arguments:
    - text: date of birth as entered
    - today: current day
    - errors: dictionary that receives messages per field
    dependencies:
    - parse_date
    output arguments:
    The date of birth, or None if missing or invalid
    """
    if not text.strip():
        errors["birth_date"] = MSG_REQUIRED
        return None
    birth_date = parse_date(text)
    if (
        birth_date is None
        or birth_date > today
        or birth_date < _years_before(today, MAX_AGE_YEARS)
    ):
        errors["birth_date"] = MSG_BIRTH_DATE
        return None
    return birth_date


def _check_contact(entered: PatientInput, errors: dict) -> dict:
    """
    Check the optional contact details (table 6).

    input arguments:
    - entered: master data as entered
    - errors: dictionary that receives messages per field
    dependencies:
    - none
    output arguments:
    Optional details, empty ones as None (dict)
    """
    details = {
        "address": entered.address.strip(),
        "phone": entered.phone.strip(),
        "email": entered.email.strip(),
        "emergency_contact": entered.emergency_contact.strip(),
    }
    for field in ("address", "emergency_contact"):
        if len(details[field]) > MAX_TEXT_LENGTH:
            errors[field] = MSG_TEXT_LENGTH
    if details["phone"] and not _PHONE_PATTERN.fullmatch(details["phone"]):
        errors["phone"] = MSG_PHONE
    email = details["email"]
    if email and (
        len(email) > MAX_TEXT_LENGTH or not _EMAIL_PATTERN.fullmatch(email)
    ):
        errors["email"] = MSG_EMAIL
    return {field: value or None for field, value in details.items()}


def check_patient(
    entered: PatientInput, today: date
) -> tuple[PatientData | None, dict[str, str]]:
    """
    Check master data against GR-01, GR-02 and table 6.

    The uniqueness of the insurance number (GR-05) needs the database
    and is checked by the service.

    input arguments:
    - entered: master data as entered
    - today: current day
    dependencies:
    - checks of names, date of birth and contact details
    output arguments:
    Checked data and an empty dictionary, or None and the German
    message per invalid field
    """
    errors: dict[str, str] = {}
    first_name, last_name = _check_names(entered, errors)
    birth_date = _check_birth_date(entered.birth_date, today, errors)
    sex = _choice(Sex, entered.sex)
    if sex is None:
        errors["sex"] = MSG_REQUIRED
    insurance_type = _choice(InsuranceType, entered.insurance_type)
    if insurance_type is None:
        errors["insurance_type"] = MSG_REQUIRED
    number = normalize_insurance_number(
        entered.insurance_number, insurance_type
    )
    if not number:
        errors["insurance_number"] = MSG_REQUIRED
    elif insurance_type and not is_valid_insurance_number(
        number, insurance_type
    ):
        errors["insurance_number"] = MSG_INSURANCE_NUMBER
    details = _check_contact(entered, errors)
    if errors:
        return None, errors
    return (
        PatientData(
            first_name=first_name,
            last_name=last_name,
            birth_date=birth_date,
            sex=sex,
            insurance_type=insurance_type,
            insurance_number=number,
            **details,
        ),
        {},
    )


def check_consent_date(
    text: str, today: date, granted_on: date | None = None
) -> tuple[date | None, str | None]:
    """
    Check the date of a consent or of its revocation (US-03).

    input arguments:
    - text: date as entered
    - today: current day
    - granted_on: date of the consent when a revocation is checked
    dependencies:
    - parse_date
    output arguments:
    The date and None, or None and a German message
    """
    if not text.strip():
        return None, MSG_REQUIRED
    day = parse_date(text)
    if day is None:
        return None, MSG_DATE
    if day > today:
        return None, MSG_FUTURE_DATE
    if granted_on is not None and day < granted_on:
        return None, MSG_REVOCATION_BEFORE_GRANT
    return day, None
