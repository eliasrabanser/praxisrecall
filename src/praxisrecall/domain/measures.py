"""
Rules for vaccinations and preventive examinations (US-10, US-11).

Both are performed measures with a measure code and a date; the code
links them to the recall rules. Codes are freely maintainable, so new
measures need no change of the program (specification, section 2): a
code of a recall rule is suggested and named like a standard measure
(Ä-27). The rules cover GR-12, GR-32 and table 6.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from praxisrecall.domain.patients import MSG_REQUIRED
from praxisrecall.domain.record import (
    check_external_source,
    check_past_date,
    check_text,
)

#: Measure codes of vaccinations start with this prefix (Ä-09).
VACCINATION_PREFIX = "IMPF_"
#: Measures of the standard recall rules RR-01 to RR-05 (table 3, Ä-09)
#: and further common measures, offered as suggestions with their names.
STANDARD_MEASURES: dict[str, str] = {
    "VORS_CHECKUP": "Gesundheitsuntersuchung",
    "IMPF_TETANUS": "Tetanus-Auffrischimpfung",
    "IMPF_INFLUENZA": "Grippeschutzimpfung",
    "KONTR_DIABETES": "Diabetes-Kontrolle",
    "IMPF_PNEUMOKOKKEN": "Pneumokokken-Impfung",
    "IMPF_COVID19": "COVID-19-Impfung",
    "VORS_HAUTKREBS": "Hautkrebs-Screening",
}
MAX_BATCH_LENGTH = 20
#: Length of the result of an examination (Ä-11).
MAX_RESULT_LENGTH = 2000

MSG_CODE = (
    "Bitte einen Maßnahmen-Code aus Großbuchstaben, Ziffern und "
    "Unterstrich eingeben, z. B. IMPF_TETANUS."
)
MSG_VACCINATION_CODE = "Codes von Impfungen beginnen mit IMPF_."
MSG_EXAM_CODE = "Impfungen bitte im Register „Impfungen“ dokumentieren."
MSG_BATCH = "Bei Impfungen der Praxis ist die Chargennummer Pflicht."
MSG_BATCH_LENGTH = "Bitte höchstens 20 Zeichen eingeben."

_CODE = re.compile(r"[A-Z][A-Z0-9_]{2,39}")


def measure_label(code: str, names: Mapping[str, str] | None = None) -> str:
    """
    Name a measure for display.

    input arguments:
    - code: measure code
    - names: names of further codes, e.g. of the recall rules (Ä-27)
    dependencies:
    - STANDARD_MEASURES
    output arguments:
    German name of a standard measure, else the name given for the
    code, otherwise the code itself
    """
    if code in STANDARD_MEASURES:
        return STANDARD_MEASURES[code]
    return (names or {}).get(code, code)


def suggestions(
    vaccination: bool | None, names: Mapping[str, str] | None = None
) -> list[tuple[str, str]]:
    """
    List the measure codes offered as suggestions in a form.

    The standard measures come first, further codes follow by code;
    standard measures keep their own names.

    input arguments:
    - vaccination: True for vaccinations, False for examinations, None
      for both
    - names: names of further codes, e.g. of the recall rules (Ä-27)
    dependencies:
    - STANDARD_MEASURES
    output arguments:
    Pairs of code and name (list)
    """
    merged = dict(STANDARD_MEASURES)
    for code, name in sorted((names or {}).items()):
        merged.setdefault(code, name)
    return [
        (code, name)
        for code, name in merged.items()
        if vaccination is None
        or code.startswith(VACCINATION_PREFIX) == vaccination
    ]


def check_code_format(text: str, errors: dict) -> str | None:
    """
    Check the format of a measure code (Ä-09).

    input arguments:
    - text: code as entered
    - errors: dictionary that receives messages per field
    dependencies:
    - none
    output arguments:
    Code in upper case, or None if invalid
    """
    code = text.strip().upper()
    if not code:
        errors["measure_code"] = MSG_REQUIRED
        return None
    if not _CODE.fullmatch(code):
        errors["measure_code"] = MSG_CODE
        return None
    return code


def check_code(text: str, vaccination: bool, errors: dict) -> str | None:
    """
    Check a measure code of a vaccination or examination (Ä-09).

    input arguments:
    - text: code as entered
    - vaccination: True for vaccinations, False for examinations
    - errors: dictionary that receives messages per field
    dependencies:
    - check_code_format
    output arguments:
    Code in upper case, or None if invalid
    """
    code = check_code_format(text, errors)
    if code is None:
        return None
    if code.startswith(VACCINATION_PREFIX) != vaccination:
        errors["measure_code"] = (
            MSG_VACCINATION_CODE if vaccination else MSG_EXAM_CODE
        )
        return None
    return code


@dataclass(frozen=True)
class VaccinationData:
    """
    Checked vaccination (US-10, GR-32).

    attributes:
    - measure_code: code of the measure, e.g. "IMPF_TETANUS"
    - performed_on: day of the vaccination
    - vaccine: vaccine used
    - batch_number: batch number, or None for external vaccinations
    - vaccinated_by_id: doctor responsible for the vaccination
      (§ 22 IfSG, AE-24), or None for external vaccinations
    - external_source: place outside the practice, or None
    """

    measure_code: str
    performed_on: date
    vaccine: str
    batch_number: str | None
    vaccinated_by_id: int | None
    external_source: str | None


def check_vaccination(
    entered: dict[str, str], today: date, doctor_ids: set[int]
) -> tuple[VaccinationData | None, dict[str, str]]:
    """
    Check a vaccination against US-10, GR-12, GR-32 and table 6.

    input arguments:
    - entered: form values measure_code, vaccine, performed_on,
      batch_number, vaccinated_by and external_source
    - today: current day
    - doctor_ids: doctors who may be responsible for a vaccination;
      medical assistants may vaccinate on medical order, but the
      responsibility stays with a doctor (AE-24)
    dependencies:
    - check_code, check_text, check_past_date, check_external_source
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    code = check_code(entered.get("measure_code", ""), True, errors)
    vaccine = check_text(entered.get("vaccine", ""), "vaccine", errors)
    day = check_past_date(
        entered.get("performed_on", ""), today, "performed_on", errors
    )
    person = entered.get("vaccinated_by", "")
    person_id = int(person) if person.isdigit() else None
    if person_id not in doctor_ids:
        person_id = None
    external = check_external_source(
        person_id, entered.get("external_source", ""), errors
    )
    batch = entered.get("batch_number", "").strip() or None
    if batch and len(batch) > MAX_BATCH_LENGTH:
        errors["batch_number"] = MSG_BATCH_LENGTH
    elif batch is None and person_id is not None:
        errors["batch_number"] = MSG_BATCH
    if errors:
        return None, errors
    return VaccinationData(code, day, vaccine, batch, person_id, external), {}


@dataclass(frozen=True)
class ExamData:
    """
    Checked preventive or follow-up examination (US-11).

    attributes:
    - measure_code: code of the measure, e.g. "VORS_CHECKUP"
    - performed_on: day of the examination
    - result: result of the examination
    """

    measure_code: str
    performed_on: date
    result: str


def check_exam(
    entered: dict[str, str], today: date
) -> tuple[ExamData | None, dict[str, str]]:
    """
    Check an examination against US-11, GR-12 and table 6.

    input arguments:
    - entered: form values measure_code, performed_on and result; the
      result may span several lines and hold up to 2,000 characters
    - today: current day
    dependencies:
    - check_code, check_past_date, check_text
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    code = check_code(entered.get("measure_code", ""), False, errors)
    day = check_past_date(
        entered.get("performed_on", ""), today, "performed_on", errors
    )
    text = entered.get("result", "").replace("\r\n", "\n")
    result = check_text(text, "result", errors, max_length=MAX_RESULT_LENGTH)
    if errors:
        return None, errors
    return ExamData(code, day, result), {}
