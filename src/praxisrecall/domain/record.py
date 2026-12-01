"""
Rules for entries of the medical record (US-06 to US-08).

The rules cover GR-09, GR-10, GR-13, GR-32, GR-34 and table 6. Entries
are never deleted: diagnoses are closed, allergies lifted and
medications discontinued, each with a date (GR-06, GR-07).
"""

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from praxisrecall.domain.accounts import MAX_TEXT_LENGTH
from praxisrecall.domain.patients import (
    MSG_DATE,
    MSG_FUTURE_DATE,
    MSG_REQUIRED,
    MSG_TEXT_LENGTH,
    parse_date,
)


class DiagnosisKind(StrEnum):
    """Kind of a diagnosis (enumeration Diagnoseart, table 2)."""

    ACUTE = "acute"
    CHRONIC = "chronic"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            DiagnosisKind.ACUTE: "akut",
            DiagnosisKind.CHRONIC: "chronisch",
        }[self]


#: Trigger of the entry that documents "no known allergies" (GR-13).
NONE_KNOWN = "keine bekannt"

MSG_ICD10 = "Format: z. B. E11 oder E11.9."
MSG_CLOSED_BEFORE = (
    "Das Abschlussdatum darf nicht vor dem Feststellungsdatum liegen."
)
MSG_LIFTED_BEFORE = "Das Datum darf nicht vor der Erfassung liegen."
MSG_MEDICATION_DATES = (
    "Das Startdatum darf nicht in der Zukunft und das Enddatum nicht vor "
    "dem Startdatum liegen."
)
MSG_EXTERNAL = (
    "Bitte die externe Stelle angeben, z. B. den Namen der Praxis oder Klinik."
)
MSG_NONE_KNOWN_AS_TRIGGER = (
    "„keine bekannt“ bitte über die eigene Schaltfläche dokumentieren."
)

_ICD10_PATTERN = re.compile(r"[A-Z][0-9]{2}(\.[0-9]{1,2})?")
_EXTERNAL_MIN, _EXTERNAL_MAX = 2, 100


def text_length_message(limit: int) -> str:
    """
    Compose the message for a text that is too long (table 6).

    input arguments:
    - limit: highest permitted number of characters
    dependencies:
    - none
    output arguments:
    German message, e.g. "Bitte höchstens 2.000 Zeichen eingeben."
    """
    if limit == MAX_TEXT_LENGTH:
        return MSG_TEXT_LENGTH
    return f"Bitte höchstens {limit:,} Zeichen eingeben.".replace(",", ".")


def check_text(
    value: str,
    field: str,
    errors: dict,
    required: bool = True,
    max_length: int = MAX_TEXT_LENGTH,
):
    """
    Check a free text field (table 6, all other fields).

    input arguments:
    - value: text as entered
    - field: name of the field for messages
    - errors: dictionary that receives messages per field
    - required: True for mandatory fields
    - max_length: highest permitted number of characters
    dependencies:
    - text_length_message
    output arguments:
    Text without surrounding spaces, or None if empty
    """
    stripped = value.strip()
    if not stripped:
        if required:
            errors[field] = MSG_REQUIRED
        return None
    if len(stripped) > max_length:
        errors[field] = text_length_message(max_length)
    return stripped


def check_past_date(
    text: str, today: date, field: str, errors: dict
) -> date | None:
    """
    Check the date of an event that has already happened (table 6).

    input arguments:
    - text: date as entered (TT.MM.JJJJ)
    - today: current day
    - field: name of the field for messages
    - errors: dictionary that receives messages per field
    dependencies:
    - parse_date
    output arguments:
    The date, or None if missing or invalid
    """
    if not text.strip():
        errors[field] = MSG_REQUIRED
        return None
    day = parse_date(text)
    if day is None:
        errors[field] = MSG_DATE
        return None
    if day > today:
        errors[field] = MSG_FUTURE_DATE
        return None
    return day


@dataclass(frozen=True)
class DiagnosisData:
    """
    Checked diagnosis (US-06).

    attributes:
    - icd10_code: ICD-10 code in upper case
    - designation: name of the diagnosis
    - kind: acute or chronic
    - diagnosed_on: day of the diagnosis
    """

    icd10_code: str
    designation: str
    kind: DiagnosisKind
    diagnosed_on: date


def check_diagnosis(
    icd10_code: str,
    designation: str,
    kind: str,
    diagnosed_on: str,
    today: date,
) -> tuple[DiagnosisData | None, dict[str, str]]:
    """
    Check a diagnosis against US-06 and table 6.

    input arguments:
    - icd10_code: ICD-10 code as entered
    - designation: name as entered
    - kind: submitted value of the kind
    - diagnosed_on: day of the diagnosis as entered
    - today: current day
    dependencies:
    - check_text, check_past_date
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    code = icd10_code.strip().upper()
    if not code:
        errors["icd10_code"] = MSG_REQUIRED
    elif not _ICD10_PATTERN.fullmatch(code):
        errors["icd10_code"] = MSG_ICD10
    name = check_text(designation, "designation", errors)
    try:
        chosen = DiagnosisKind(kind)
    except ValueError:
        chosen = None
        errors["kind"] = MSG_REQUIRED
    day = check_past_date(diagnosed_on, today, "diagnosed_on", errors)
    if errors:
        return None, errors
    return DiagnosisData(code, name, chosen, day), {}


def check_end_date(
    text: str, today: date, start: date, message: str
) -> tuple[date | None, str | None]:
    """
    Check the date that ends an entry (GR-09, GR-34).

    input arguments:
    - text: date as entered
    - today: current day
    - start: day the entry began
    - message: message if the date lies before the start
    dependencies:
    - check_past_date
    output arguments:
    The date and None, or None and a German message
    """
    errors: dict[str, str] = {}
    day = check_past_date(text, today, "date", errors)
    if errors:
        return None, errors["date"]
    if day < start:
        return None, message
    return day, None


@dataclass(frozen=True)
class AllergyData:
    """
    Checked allergy or intolerance (US-07).

    attributes:
    - trigger: substance that triggers the reaction
    - reaction: observed reaction, or None
    """

    trigger: str
    reaction: str | None


def check_allergy(
    trigger: str, reaction: str
) -> tuple[AllergyData | None, dict[str, str]]:
    """
    Check an allergy (US-07, table 6).

    input arguments:
    - trigger: trigger as entered
    - reaction: reaction as entered (optional)
    dependencies:
    - check_text
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    cause = check_text(trigger, "trigger", errors)
    if cause and cause.casefold() == NONE_KNOWN:
        errors["trigger"] = MSG_NONE_KNOWN_AS_TRIGGER
    effect = check_text(reaction, "reaction", errors, required=False)
    if errors:
        return None, errors
    return AllergyData(cause, effect), {}


@dataclass(frozen=True)
class MedicationData:
    """
    Checked medication (US-08, GR-10, GR-32).

    attributes:
    - substance: active substance
    - dosage: dosage, e.g. "1000 mg"
    - schedule: intake schedule, e.g. "1-0-1"
    - start_date: first day
    - end_date: last day, or None
    - prescribed_by_id: prescribing doctor of the practice, or None
    - external_source: prescribing place outside the practice, or None
    """

    substance: str
    dosage: str
    schedule: str
    start_date: date
    end_date: date | None
    prescribed_by_id: int | None
    external_source: str | None


def check_external_source(
    person_id: int | None, external: str, errors: dict
) -> str | None:
    """
    Check the place outside the practice (GR-32, table 6).

    input arguments:
    - person_id: selected person of the practice, or None
    - external: external place as entered
    - errors: dictionary that receives messages per field
    dependencies:
    - none
    output arguments:
    The external place, or None if a person of the practice is chosen
    """
    if person_id is not None:
        return None
    place = external.strip()
    if not _EXTERNAL_MIN <= len(place) <= _EXTERNAL_MAX:
        errors["external_source"] = MSG_EXTERNAL
        return None
    return place


def check_medication(
    entered: dict[str, str], today: date, doctor_ids: set[int]
) -> tuple[MedicationData | None, dict[str, str]]:
    """
    Check a medication (US-08, GR-10, GR-32, table 6).

    input arguments:
    - entered: form values substance, dosage, schedule, start_date,
      end_date, prescribed_by and external_source
    - today: current day
    - doctor_ids: active doctors who may prescribe
    dependencies:
    - check_text, parse_date, check_external_source
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    texts = {
        field: check_text(entered.get(field, ""), field, errors)
        for field in ("substance", "dosage", "schedule")
    }
    start = parse_date(entered.get("start_date", ""))
    end_text = entered.get("end_date", "").strip()
    end = parse_date(end_text) if end_text else None
    if not entered.get("start_date", "").strip():
        errors["start_date"] = MSG_REQUIRED
    elif start is None or (end_text and end is None):
        errors["start_date"] = MSG_DATE
    elif start > today or (end is not None and end < start):
        errors["start_date"] = MSG_MEDICATION_DATES
    person = entered.get("prescribed_by", "")
    person_id = int(person) if person.isdigit() else None
    if person_id is not None and person_id not in doctor_ids:
        person_id = None
    external = check_external_source(
        person_id, entered.get("external_source", ""), errors
    )
    if errors:
        return None, errors
    return (
        MedicationData(
            substance=texts["substance"],
            dosage=texts["dosage"],
            schedule=texts["schedule"],
            start_date=start,
            end_date=end,
            prescribed_by_id=person_id,
            external_source=external,
        ),
        {},
    )


def is_current_medication(end_date: date | None, today: date) -> bool:
    """
    Check whether a medication belongs to the current medication (US-08).

    Discontinuing sets the end date to today (GR-10); the medication
    then moves to the history at once.

    input arguments:
    - end_date: last day, or None
    - today: current day
    dependencies:
    - none
    output arguments:
    True if there is no end date or it lies after today
    """
    return end_date is None or end_date > today
