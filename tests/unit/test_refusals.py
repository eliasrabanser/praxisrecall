"""Unit tests of the rules for refused measures (US-31, GR-35, GR-36)."""

from datetime import date

import pytest

from praxisrecall.domain.patients import (
    MSG_DATE,
    MSG_FUTURE_DATE,
    MSG_REQUIRED,
)
from praxisrecall.domain.recall import (
    DueFilter,
    HintKind,
    HintStatus,
    hint_status,
)
from praxisrecall.domain.refusals import (
    MSG_FOLLOW_UP_LIMIT,
    MSG_FOLLOW_UP_ORDER,
    MSG_WITHDRAWN_BEFORE,
    RefusalState,
    check_refusal,
    default_follow_up,
    refusal_state,
)

TODAY = date(2026, 12, 1)
REFUSAL = {
    "refused_on": "01.12.2026",
    "follow_up_on": "01.12.2027",
    "explanation": "Über Nutzen und Risiken aufgeklärt.\r\nLehnt ab.",
}


@pytest.mark.parametrize(
    ("interval", "expected"),
    [
        (3, date(2027, 3, 1)),
        (12, date(2027, 12, 1)),
        (36, date(2027, 12, 1)),
        (120, date(2027, 12, 1)),
        (None, date(2027, 12, 1)),
    ],
)
def test_follow_up_is_the_interval_but_at_most_a_year(interval, expected):
    """GR-36: preset after the interval of the rule, at most 12 months."""
    assert default_follow_up(TODAY, interval) == expected


def test_follow_up_keeps_the_end_of_the_month():
    """A day missing in the target month becomes its last day."""
    assert default_follow_up(date(2026, 11, 30), 3) == date(2027, 2, 28)


@pytest.mark.parametrize(
    ("today", "withdrawn", "performed", "expected"),
    [
        (TODAY, None, None, RefusalState.ACTIVE),
        (date(2027, 11, 30), None, None, RefusalState.ACTIVE),
        (date(2027, 12, 1), None, None, RefusalState.DUE_AGAIN),
        (date(2026, 12, 5), date(2026, 12, 5), None, RefusalState.WITHDRAWN),
        (date(2026, 12, 4), date(2026, 12, 5), None, RefusalState.ACTIVE),
        (TODAY, None, date(2026, 12, 1), RefusalState.PERFORMED),
        (TODAY, None, date(2026, 11, 30), RefusalState.ACTIVE),
        (date(2028, 1, 1), date(2027, 1, 1), None, RefusalState.WITHDRAWN),
    ],
)
def test_refusal_applies_until_the_day_before_the_follow_up(
    today, withdrawn, performed, expected
):
    """GR-35: withdrawal and a later measure end a refusal earlier."""
    state = refusal_state(
        date(2026, 12, 1), date(2027, 12, 1), withdrawn, performed, today
    )
    assert state is expected


def test_states_have_german_names():
    """The register names the state of every refusal."""
    assert RefusalState.ACTIVE.label == "gilt bis zur Wiedervorlage"
    assert RefusalState.DUE_AGAIN.label == "Wiedervorlage erreicht"
    assert RefusalState.WITHDRAWN.label == "zurückgenommen"
    assert RefusalState.PERFORMED.label == "Maßnahme durchgeführt"


def test_valid_refusal_is_accepted():
    """Line breaks of the explanation are stored as line feeds."""
    data, errors = check_refusal(REFUSAL, TODAY)
    assert errors == {}
    assert data.refused_on == TODAY
    assert data.follow_up_on == date(2027, 12, 1)
    assert data.explanation == "Über Nutzen und Risiken aufgeklärt.\nLehnt ab."
    assert data.withdrawn_on is None


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"refused_on": ""}, "refused_on", MSG_REQUIRED),
        ({"refused_on": "31.02.2026"}, "refused_on", MSG_DATE),
        ({"refused_on": "02.12.2026"}, "refused_on", MSG_FUTURE_DATE),
        ({"follow_up_on": ""}, "follow_up_on", MSG_REQUIRED),
        ({"follow_up_on": "1.12.2027"}, "follow_up_on", MSG_DATE),
        ({"follow_up_on": "01.12.2026"}, "follow_up_on", MSG_FOLLOW_UP_ORDER),
        ({"follow_up_on": "30.11.2026"}, "follow_up_on", MSG_FOLLOW_UP_ORDER),
        ({"follow_up_on": "02.12.2028"}, "follow_up_on", MSG_FOLLOW_UP_LIMIT),
        ({"explanation": "  "}, "explanation", MSG_REQUIRED),
        (
            {"explanation": "x" * 2001},
            "explanation",
            "Bitte höchstens 2.000 Zeichen eingeben.",
        ),
    ],
)
def test_invalid_refusals_name_the_field(changes, field, message):
    """Table 6: one German message at the field that causes it."""
    data, errors = check_refusal({**REFUSAL, **changes}, TODAY)
    assert data is None
    assert errors[field] == message


def test_follow_up_may_lie_24_months_after_the_refusal():
    """GR-36: the limit itself is allowed."""
    data, errors = check_refusal(
        {**REFUSAL, "follow_up_on": "01.12.2028"}, TODAY
    )
    assert errors == {}
    assert data.follow_up_on == date(2028, 12, 1)


def test_follow_up_is_checked_without_valid_refusal_day():
    """An invalid day of the refusal is reported at its own field only."""
    _, errors = check_refusal(
        {**REFUSAL, "refused_on": "02.12.2026", "follow_up_on": "01.01.2027"},
        TODAY,
    )
    assert set(errors) == {"refused_on"}


def test_withdrawal_is_checked_only_in_the_edit_form():
    """The day of a withdrawal exists only for a stored refusal."""
    entered = {**REFUSAL, "withdrawn_on": "30.11.2026"}
    data, errors = check_refusal(entered, TODAY)
    assert errors == {}
    assert data.withdrawn_on is None
    _, errors = check_refusal(entered, TODAY, withdrawal=True)
    assert errors == {"withdrawn_on": MSG_WITHDRAWN_BEFORE}
    _, errors = check_refusal(
        {**REFUSAL, "withdrawn_on": "02.12.2026"}, TODAY, withdrawal=True
    )
    assert errors == {"withdrawn_on": MSG_FUTURE_DATE}
    data, errors = check_refusal(
        {**REFUSAL, "withdrawn_on": "01.12.2026"}, TODAY, withdrawal=True
    )
    assert errors == {}
    assert data.withdrawn_on == TODAY


@pytest.mark.parametrize(
    ("kind", "planned", "declined", "expected"),
    [
        (HintKind.OVERDUE, False, False, HintStatus.OPEN),
        (HintKind.OVERDUE, False, True, HintStatus.DECLINED),
        (HintKind.DUE, False, True, HintStatus.DECLINED),
        (HintKind.DUE, True, True, HintStatus.PLANNED),
        (HintKind.INCOMPLETE, False, True, HintStatus.OPEN),
    ],
)
def test_planned_comes_before_declined(kind, planned, declined, expected):
    """GR-35: a refusal lets only open due and overdue hints rest."""
    assert hint_status(kind, planned, declined) is expected


def test_declined_hints_appear_under_all_and_declined_only():
    """US-31 AK 2: not among the overdue hints of D09."""
    due_on = date(2025, 1, 1)
    status, kind = HintStatus.DECLINED, HintKind.OVERDUE
    matching = {
        item for item in DueFilter if item.matches(kind, status, due_on, TODAY)
    }
    assert matching == {DueFilter.ALL, DueFilter.DECLINED}
    assert DueFilter.DECLINED.label == "Abgelehnt"
    assert HintStatus.DECLINED.label == "abgelehnt"
