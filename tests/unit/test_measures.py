"""Tests of the rules for vaccinations and examinations (US-10, US-11)."""

from datetime import date

from praxisrecall.domain.measures import (
    MSG_BATCH,
    MSG_CODE,
    MSG_EXAM_CODE,
    MSG_VACCINATION_CODE,
    STANDARD_MEASURES,
    check_exam,
    check_vaccination,
    measure_label,
    suggestions,
)
from praxisrecall.domain.patients import MSG_FUTURE_DATE
from praxisrecall.domain.record import MSG_EXTERNAL

TODAY = date(2026, 12, 1)
DOCTOR = 3
VACCINATION = {
    "measure_code": "impf_tetanus",
    "vaccine": "Td-Impfstoff",
    "performed_on": "12.03.2015",
    "batch_number": "AB1234",
    "vaccinated_by": str(DOCTOR),
    "external_source": "",
}


def test_vaccination_of_the_practice():
    """Practice vaccinations need doctor and batch (US-10, GR-32)."""
    data, errors = check_vaccination(VACCINATION, TODAY, {DOCTOR})
    assert errors == {}
    assert data.measure_code == "IMPF_TETANUS"
    _, errors = check_vaccination(
        {**VACCINATION, "batch_number": ""}, TODAY, {DOCTOR}
    )
    assert errors == {"batch_number": MSG_BATCH}


def test_external_vaccination_needs_no_batch():
    """Entries from the vaccination card name the place (US-10 AK 4)."""
    entered = {
        **VACCINATION,
        "vaccinated_by": "",
        "batch_number": "",
        "external_source": "Impfpass, Praxis Dr. Huber",
    }
    data, errors = check_vaccination(entered, TODAY, {DOCTOR})
    assert errors == {}
    assert data.batch_number is None
    assert data.vaccinated_by_id is None
    _, errors = check_vaccination(
        {**entered, "external_source": ""}, TODAY, {DOCTOR}
    )
    assert errors == {"external_source": MSG_EXTERNAL}


def test_vaccination_date_is_not_in_the_future():
    """The day of a vaccination lies in the past (GR-12)."""
    _, errors = check_vaccination(
        {**VACCINATION, "performed_on": "02.12.2026"}, TODAY, {DOCTOR}
    )
    assert errors == {"performed_on": MSG_FUTURE_DATE}


def test_codes_separate_vaccinations_and_examinations():
    """Vaccination codes start with IMPF_ (Ä-09)."""
    _, errors = check_vaccination(
        {**VACCINATION, "measure_code": "VORS_CHECKUP"}, TODAY, {DOCTOR}
    )
    assert errors == {"measure_code": MSG_VACCINATION_CODE}
    _, errors = check_exam(
        {
            "measure_code": "IMPF_TETANUS",
            "performed_on": "01.12.2026",
            "result": "x",
        },
        TODAY,
    )
    assert errors == {"measure_code": MSG_EXAM_CODE}
    _, errors = check_exam(
        {
            "measure_code": "Check-up!",
            "performed_on": "01.12.2026",
            "result": "x",
        },
        TODAY,
    )
    assert errors == {"measure_code": MSG_CODE}


def test_examination_records_kind_date_and_result():
    """Kind, date and result are recorded (US-11 AK 1)."""
    data, errors = check_exam(
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "02.12.2023",
            "result": "unauffällig",
        },
        TODAY,
    )
    assert errors == {}
    assert data.result == "unauffällig"


def test_standard_measures_are_suggested_by_kind():
    """Suggestions start with the standard recall rules (table 3)."""
    assert [code for code, _ in suggestions(True)] == [
        "IMPF_TETANUS",
        "IMPF_INFLUENZA",
        "IMPF_PNEUMOKOKKEN",
        "IMPF_COVID19",
    ]
    assert [code for code, _ in suggestions(False)] == [
        "VORS_CHECKUP",
        "KONTR_DIABETES",
        "VORS_HAUTKREBS",
    ]
    assert measure_label("IMPF_TETANUS") == "Tetanus-Auffrischimpfung"
    assert measure_label("IMPF_MASERN") == "IMPF_MASERN"


def test_codes_of_recall_rules_complete_the_suggestions():
    """Further codes follow the standard measures by kind (Ä-27)."""
    names = {
        "KONTR_TSH": "TSH-Kontrolle",
        "IMPF_FSME": "FSME-Auffrischimpfung",
        "IMPF_TETANUS": "Tetanus ab 18 Jahren",
    }
    vaccinations = suggestions(True, names)
    assert vaccinations == [
        *suggestions(True),
        ("IMPF_FSME", "FSME-Auffrischimpfung"),
    ]
    assert suggestions(False, names)[-1] == ("KONTR_TSH", "TSH-Kontrolle")
    assert len(suggestions(None, names)) == len(STANDARD_MEASURES) + 2
    assert measure_label("IMPF_FSME", names) == "FSME-Auffrischimpfung"
    assert measure_label("IMPF_TETANUS", names) == "Tetanus-Auffrischimpfung"
    assert measure_label("IMPF_MASERN", names) == "IMPF_MASERN"


def test_result_holds_up_to_2000_characters():
    """The result may be long; line breaks count once (Ä-11)."""
    base = {"measure_code": "VORS_CHECKUP", "performed_on": "01.12.2026"}
    _, errors = check_exam({**base, "result": "x" * 2000}, TODAY)
    assert errors == {}
    _, errors = check_exam({**base, "result": "x" * 2001}, TODAY)
    assert errors == {"result": "Bitte höchstens 2.000 Zeichen eingeben."}
    data, errors = check_exam({**base, "result": "ab\r\n" * 600}, TODAY)
    assert errors == {}
    assert "\r" not in data.result
