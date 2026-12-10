"""
Refusal of a due measure after informed consent discussion (US-31).

A doctor documents that a person refuses a due or overdue measure after
being informed about it; informing is part of the record (§ 630f Abs. 2
S. 1 BGB). Until the follow-up day the hint of the measure has the
status "abgelehnt" and does not count as overdue (GR-28, GR-35); from
then on the recall check opens it again, so that the measure can be
addressed at a later contact. The rules cover GR-35, GR-36 and the
fields of the form in table 6 (Ä-34, AE-36).
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from praxisrecall.domain.patients import MSG_DATE, MSG_REQUIRED, parse_date
from praxisrecall.domain.recall import add_months
from praxisrecall.domain.record import check_past_date, check_text

#: Longest time between refusal and follow-up in months (GR-36).
MAX_FOLLOW_UP_MONTHS = 24
#: Longest preset time between refusal and follow-up in months (GR-36).
DEFAULT_FOLLOW_UP_MONTHS = 12
#: Length of the documented information and reasons, as for results.
MAX_EXPLANATION_LENGTH = 2000

MSG_FOLLOW_UP_ORDER = (
    "Die Wiedervorlage muss nach dem Tag der Ablehnung liegen."
)
MSG_FOLLOW_UP_LIMIT = (
    "Die Wiedervorlage darf höchstens 24 Monate nach der Ablehnung liegen."
)
MSG_WITHDRAWN_BEFORE = "Die Rücknahme darf nicht vor der Ablehnung liegen."


class RefusalState(StrEnum):
    """State of a refusal on a day (GR-35)."""

    ACTIVE = "active"
    DUE_AGAIN = "due_again"
    PERFORMED = "performed"
    WITHDRAWN = "withdrawn"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            RefusalState.ACTIVE: "gilt bis zur Wiedervorlage",
            RefusalState.DUE_AGAIN: "Wiedervorlage erreicht",
            RefusalState.PERFORMED: "Maßnahme durchgeführt",
            RefusalState.WITHDRAWN: "zurückgenommen",
        }[self]


@dataclass(frozen=True)
class RefusalData:
    """
    Checked refusal of a measure (US-31).

    attributes:
    - refused_on: day the person refused the measure after being informed
    - follow_up_on: day from which the measure is due again (Wiedervorlage)
    - explanation: content of the information and reasons of the person
    - withdrawn_on: day the person withdrew the refusal, or None
    """

    refused_on: date
    follow_up_on: date
    explanation: str
    withdrawn_on: date | None = None


def default_follow_up(refused_on: date, interval_months: int | None) -> date:
    """
    Preset the follow-up day of a refusal (GR-36).

    The measure is addressed again after the interval of its rule, but
    after twelve months at the latest, so that every further contact can
    be used (Rieck et al., 2022, p. 21).

    input arguments:
    - refused_on: day of the refusal
    - interval_months: interval of the recall rule, or None for rules
      without interval
    dependencies:
    - add_months
    output arguments:
    Preset follow-up day (date)
    """
    months = min(interval_months or DEFAULT_FOLLOW_UP_MONTHS, 12)
    return add_months(refused_on, months)


def refusal_state(
    refused_on: date,
    follow_up_on: date,
    withdrawn_on: date | None,
    performed_on: date | None,
    today: date,
) -> RefusalState:
    """
    Determine whether a refusal applies on a day (GR-35).

    A refusal applies from its day until the day before the follow-up.
    It ends earlier if the person withdraws it or if the measure is
    performed on the day of the refusal or later.

    input arguments:
    - refused_on: day of the refusal
    - follow_up_on: day of the follow-up
    - withdrawn_on: day of the withdrawal, or None
    - performed_on: day of the latest performed measure of the code, or
      None
    - today: reference day
    dependencies:
    - none
    output arguments:
    State of the refusal (RefusalState)
    """
    if withdrawn_on is not None and withdrawn_on <= today:
        return RefusalState.WITHDRAWN
    if performed_on is not None and performed_on >= refused_on:
        return RefusalState.PERFORMED
    if today >= follow_up_on:
        return RefusalState.DUE_AGAIN
    return RefusalState.ACTIVE


def _check_follow_up(
    text: str, refused_on: date | None, errors: dict
) -> date | None:
    """
    Check the follow-up day of a refusal (GR-36).

    input arguments:
    - text: follow-up day as entered (TT.MM.JJJJ)
    - refused_on: checked day of the refusal, or None if invalid
    - errors: dictionary that receives messages per field
    dependencies:
    - parse_date, add_months
    output arguments:
    The day, or None if missing or invalid
    """
    if not text.strip():
        errors["follow_up_on"] = MSG_REQUIRED
        return None
    day = parse_date(text)
    if day is None:
        errors["follow_up_on"] = MSG_DATE
        return None
    if refused_on is None:
        return day
    if day <= refused_on:
        errors["follow_up_on"] = MSG_FOLLOW_UP_ORDER
        return None
    if day > add_months(refused_on, MAX_FOLLOW_UP_MONTHS):
        errors["follow_up_on"] = MSG_FOLLOW_UP_LIMIT
        return None
    return day


def check_refusal(
    entered: dict[str, str], today: date, withdrawal: bool = False
) -> tuple[RefusalData | None, dict[str, str]]:
    """
    Check a refusal against US-31, GR-36 and table 6.

    input arguments:
    - entered: form values refused_on, follow_up_on, explanation and,
      when a stored refusal is corrected, withdrawn_on
    - today: current day
    - withdrawal: True if the form offers the day of a withdrawal
    dependencies:
    - check_past_date, check_text, _check_follow_up
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    refused_on = check_past_date(
        entered.get("refused_on", ""), today, "refused_on", errors
    )
    follow_up_on = _check_follow_up(
        entered.get("follow_up_on", ""), refused_on, errors
    )
    text = entered.get("explanation", "").replace("\r\n", "\n")
    explanation = check_text(
        text, "explanation", errors, max_length=MAX_EXPLANATION_LENGTH
    )
    withdrawn_on = None
    withdrawn_text = entered.get("withdrawn_on", "") if withdrawal else ""
    if withdrawn_text.strip():
        withdrawn_on = check_past_date(
            withdrawn_text, today, "withdrawn_on", errors
        )
        if (
            withdrawn_on is not None
            and refused_on is not None
            and withdrawn_on < refused_on
        ):
            errors["withdrawn_on"] = MSG_WITHDRAWN_BEFORE
    if errors:
        return None, errors
    return RefusalData(refused_on, follow_up_on, explanation, withdrawn_on), {}
