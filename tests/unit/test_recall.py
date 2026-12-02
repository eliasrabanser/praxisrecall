"""Tests of the recall rules GR-19 to GR-24 and GR-27 (specification 3.1)."""

from datetime import date

from praxisrecall.domain.appointments import AppointmentKind
from praxisrecall.domain.patients import MSG_REQUIRED, Sex
from praxisrecall.domain.recall import (
    MSG_LIMITS,
    MSG_PREFIX,
    STANDARD_RULES,
    DueFilter,
    HintKind,
    HintStatus,
    PersonFacts,
    add_months,
    assess,
    check_rule,
    distance_text,
    full_months,
    is_applicable,
    month_end,
    preview,
    rule_sentence,
    week_end,
)

#: Reference day of the mock-ups (Friday, 6 November 2026).
TODAY = date(2026, 11, 6)
CHECKUP_ONCE, CHECKUP, TETANUS, INFLUENZA, DIABETES = STANDARD_RULES
ANNA = PersonFacts(date(1968, 4, 12), Sex.FEMALE)


def person(birth=date(1968, 4, 12), sex=Sex.FEMALE, diagnoses=(), **last):
    """Return the facts of a person; keywords are codes with their day."""
    return PersonFacts(birth, sex, tuple(diagnoses), dict(last))


def test_months_are_added_up_to_the_last_day():
    """Missing days fall back to the end of the month."""
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2015, 3, 12), 120) == date(2025, 3, 12)
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert full_months(date(2025, 3, 12), TODAY) == 19
    assert full_months(date(2026, 1, 31), date(2026, 2, 28)) == 1


def test_rule_applies_by_age_sex_and_open_diagnosis():
    """Age at the reference day, sex and ICD-10 prefix (GR-19)."""
    assert is_applicable(TETANUS, ANNA, TODAY)
    assert not is_applicable(CHECKUP_ONCE, ANNA, TODAY)
    assert not is_applicable(INFLUENZA, ANNA, TODAY)
    assert not is_applicable(DIABETES, ANNA, TODAY)
    diabetic = person(diagnoses=[("E11.9", date(2019, 3, 3))])
    assert is_applicable(DIABETES, diabetic, TODAY)
    women = CHECKUP.__class__(**{**vars(CHECKUP), "sex": Sex.FEMALE})
    assert is_applicable(women, ANNA, TODAY)
    assert not is_applicable(women, person(sex=Sex.MALE), TODAY)


def test_due_date_from_prior_event_and_interval():
    """Latest measure plus interval; overdue before the day (GR-20, 22)."""
    result = assess(TETANUS, person(IMPF_TETANUS=date(2015, 3, 12)), TODAY)
    assert result.kind is HintKind.OVERDUE
    assert result.due_on == date(2025, 3, 12)
    assert result.reason == "Letzte Impfung 12.03.2015, Intervall 120 Monate"
    later = assess(TETANUS, person(IMPF_TETANUS=date(2016, 12, 1)), TODAY)
    assert later.kind is HintKind.DUE
    assert later.due_on == date(2026, 12, 1)


def test_no_hint_beyond_the_lead_time():
    """A due date more than 30 days ahead creates no hint (GR-22)."""
    result = assess(TETANUS, person(IMPF_TETANUS=date(2017, 1, 1)), TODAY)
    assert result.kind is None
    assert result.due_on == date(2027, 1, 1)
    edge = assess(TETANUS, person(IMPF_TETANUS=date(2016, 12, 6)), TODAY)
    assert edge.kind is HintKind.DUE


def test_prior_event_of_an_earlier_age_is_not_overdue():
    """Check-up at 25 makes the rule due at 35, not before (GR-20)."""
    young = date(1991, 11, 6)
    result = assess(
        CHECKUP, person(young, VORS_CHECKUP=date(2016, 5, 1)), TODAY
    )
    assert result.kind is HintKind.DUE
    assert result.due_on == TODAY
    assert result.reason.endswith("frühestens mit 35 Jahren")


def test_one_time_measure_is_done_with_any_prior_event():
    """A one-time rule needs no hint once the measure exists."""
    adult = date(1996, 2, 1)
    done = assess(
        CHECKUP_ONCE, person(adult, VORS_CHECKUP=date(2020, 1, 1)), TODAY
    )
    assert done.kind is None
    missing = assess(CHECKUP_ONCE, person(adult), TODAY)
    assert missing.kind is HintKind.OVERDUE
    assert missing.due_on == date(2014, 2, 1)


def test_first_due_date_without_prior_event():
    """Age limit, or diagnosis plus interval for diagnosis rules (GR-20)."""
    senior = person(date(1955, 3, 8))
    flu = assess(INFLUENZA, senior, TODAY)
    assert flu.due_on == date(2015, 3, 8)
    assert flu.reason == "Keine Impfung dokumentiert; fällig ab 60 Jahren"
    diabetic = person(diagnoses=[("E11.9", date(2019, 3, 3))])
    control = assess(DIABETES, diabetic, TODAY)
    assert control.due_on == date(2019, 6, 3)
    assert "Diagnose E11.9 seit 03.03.2019, Intervall 3 Monate" in (
        control.reason
    )
    checked = assess(
        DIABETES,
        person(
            diagnoses=[("E11.9", date(2019, 3, 3))],
            KONTR_DIABETES=date(2026, 8, 20),
        ),
        TODAY,
    )
    assert (checked.kind, checked.due_on) == (HintKind.DUE, date(2026, 11, 20))


def test_missing_vaccination_means_incomplete_data():
    """Without prior event and first due date: incomplete (GR-21)."""
    result = assess(TETANUS, person(date(1992, 1, 5), Sex.MALE), TODAY)
    assert result.kind is HintKind.INCOMPLETE
    assert result.due_on is None
    assert result.reason == (
        "Keine Impfung dokumentiert. Impfpass prüfen und nachtragen."
    )


def test_distance_to_the_reference_day():
    """Days below two full months, otherwise months (GR-27)."""
    assert distance_text(date(2025, 3, 12), TODAY) == "seit 19 Monaten"
    assert distance_text(date(2026, 12, 2), TODAY) == "in 26 Tagen"
    assert distance_text(date(2026, 10, 1), TODAY) == "seit 36 Tagen"
    assert distance_text(date(2026, 9, 10), TODAY) == "seit 57 Tagen"
    assert distance_text(date(2026, 9, 6), TODAY) == "seit 2 Monaten"
    assert distance_text(date(2026, 11, 5), TODAY) == "seit 1 Tag"
    assert distance_text(date(2026, 11, 7), TODAY) == "in 1 Tag"
    assert distance_text(TODAY, TODAY) == "heute"


def test_categories_of_the_overview():
    """This week ends on Sunday; overdue only under overdue (US-14 AK 1)."""
    assert week_end(TODAY) == date(2026, 11, 8)
    assert month_end(TODAY) == date(2026, 11, 30)
    sunday, next_week = date(2026, 11, 8), date(2026, 11, 9)
    due, overdue = HintKind.DUE, HintKind.OVERDUE
    open_, planned = HintStatus.OPEN, HintStatus.PLANNED
    assert DueFilter.WEEK.matches(due, open_, sunday, TODAY)
    assert not DueFilter.WEEK.matches(due, open_, next_week, TODAY)
    assert DueFilter.MONTH.matches(due, open_, next_week, TODAY)
    assert not DueFilter.WEEK.matches(overdue, open_, TODAY, TODAY)
    assert DueFilter.OVERDUE.matches(overdue, open_, TODAY, TODAY)
    assert not DueFilter.OVERDUE.matches(overdue, planned, TODAY, TODAY)
    assert DueFilter.PLANNED.matches(overdue, planned, TODAY, TODAY)
    assert DueFilter.ALL.matches(due, planned, TODAY, TODAY)
    assert not DueFilter.ALL.matches(due, HintStatus.CLOSED, TODAY, TODAY)


def entered(**changes):
    """Return form values of the tetanus rule."""
    return {
        "name": "Tetanus-Auffrischimpfung",
        "measure_code": "impf_tetanus",
        "min_age": "18",
        "max_age": "",
        "sex": "",
        "icd10_prefix": "",
        "interval_months": "120",
        "appointment_kind": "vaccination",
        "active": "1",
        **changes,
    }


def test_valid_rule_is_checked():
    """A rule as in table 3 passes; the code is written in capitals."""
    data, errors = check_rule(entered())
    assert errors == {}
    assert data == TETANUS


def test_rule_limits_are_checked():
    """Age 0–120, from ≤ to, interval 1–240 unless one-time (GR-24)."""
    cases = [
        ({"min_age": "40", "max_age": "30"}, "max_age", MSG_LIMITS),
        ({"min_age": "121"}, "min_age", MSG_LIMITS),
        ({"min_age": ""}, "min_age", MSG_REQUIRED),
        ({"interval_months": "0"}, "interval_months", MSG_LIMITS),
        ({"interval_months": "241"}, "interval_months", MSG_LIMITS),
        ({"interval_months": ""}, "interval_months", MSG_REQUIRED),
        ({"icd10_prefix": "E1A"}, "icd10_prefix", MSG_PREFIX),
        ({"appointment_kind": ""}, "appointment_kind", MSG_REQUIRED),
    ]
    for changes, field, message in cases:
        data, errors = check_rule(entered(**changes))
        assert data is None
        assert errors[field] == message, changes
    once, errors = check_rule(entered(interval_months="", one_time="1"))
    assert errors == {}
    assert once.one_time and once.interval_months is None
    prefixed, _ = check_rule(entered(icd10_prefix="e11"))
    assert prefixed.icd10_prefix == "E11"


def test_rule_reads_as_a_sentence():
    """The sentence of D12 explains the rule without its fields."""
    text = "".join(part for part, _ in rule_sentence(TETANUS))
    assert text == (
        "Für alle Personen ab 18 Jahren ist die Maßnahme IMPF_TETANUS "
        "120 Monate nach der letzten dokumentierten Impfung fällig. "
        "Fehlt eine Vorimpfung, entsteht der Hinweis „Daten unvollständig“."
    )
    diabetes = "".join(part for part, _ in rule_sentence(DIABETES))
    assert "mit offener Diagnose E11" in diabetes
    assert "3 Monate nach Feststellung der Diagnose fällig" in diabetes
    assert ("IMPF_TETANUS", "code") in rule_sentence(TETANUS)


def test_preview_counts_affected_persons():
    """The preview shows numbers per kind of hint (D12)."""
    persons = [
        person(IMPF_TETANUS=date(2015, 3, 12)),
        person(IMPF_TETANUS=date(2016, 12, 1)),
        person(IMPF_TETANUS=date(2024, 1, 1)),
        person(),
        person(date(2015, 1, 1)),
    ]
    counts = preview(TETANUS, persons, TODAY)
    assert (counts.applicable, counts.overdue, counts.due) == (4, 1, 1)
    assert (counts.incomplete, counts.without_hint) == (1, 1)


def test_standard_rules_follow_table_3():
    """RR-01 to RR-05 with the codes of Ä-09."""
    codes = [rule.measure_code for rule in STANDARD_RULES]
    assert codes == [
        "VORS_CHECKUP",
        "VORS_CHECKUP",
        "IMPF_TETANUS",
        "IMPF_INFLUENZA",
        "KONTR_DIABETES",
    ]
    assert CHECKUP_ONCE.one_time and CHECKUP_ONCE.max_age == 34
    assert not TETANUS.due_without_prior_event
    assert DIABETES.icd10_prefix == "E11"
    assert INFLUENZA.appointment_kind is AppointmentKind.VACCINATION
