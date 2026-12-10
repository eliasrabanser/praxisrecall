"""
Recall check of PraxisRecall (specification 3.1, figure 2, table 3).

The module contains the business rules GR-19 to GR-24 and GR-27 as
functions without database access. The service collects the facts of
every person, assess() derives the result of one rule for one person,
and the service stores it as recall hint (GR-33). The preview of the
rule administration (D12) uses the same function, so preview and check
always agree.
"""

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum

from praxisrecall.domain.appointments import AppointmentKind
from praxisrecall.domain.measures import VACCINATION_PREFIX, check_code_format
from praxisrecall.domain.patients import (
    MAX_AGE_YEARS,
    MSG_REQUIRED,
    Sex,
    age_on,
)
from praxisrecall.domain.record import check_text

#: Days after the reference day within which a measure is due (GR-22).
LEAD_DAYS = 30
#: Limits of the interval of a recall rule in months (GR-24).
MIN_INTERVAL, MAX_INTERVAL = 1, 240

MSG_LIMITS = "Bitte die Altersgrenzen bzw. das Intervall prüfen."
MSG_PREFIX = "Format: z. B. E11."
_PREFIX = re.compile(r"[A-Z][0-9]{1,2}")


class HintKind(StrEnum):
    """Kind of a recall hint (enumeration Hinweistyp, table 2)."""

    DUE = "due"
    OVERDUE = "overdue"
    INCOMPLETE = "incomplete"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            HintKind.DUE: "fällig",
            HintKind.OVERDUE: "überfällig",
            HintKind.INCOMPLETE: "Daten unvollständig",
        }[self]


class HintStatus(StrEnum):
    """
    Status of a recall hint (enumeration Hinweisstatus, table 2).

    "abgelehnt" follows with US-31: the person refused the measure after
    being informed, and the hint rests until the follow-up (GR-35).
    """

    OPEN = "open"
    PLANNED = "planned"
    DECLINED = "declined"
    CLOSED = "closed"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            HintStatus.OPEN: "offen",
            HintStatus.PLANNED: "eingeplant",
            HintStatus.DECLINED: "abgelehnt",
            HintStatus.CLOSED: "geschlossen",
        }[self]


class DueFilter(StrEnum):
    """Categories of the overview of due measures (D09, US-14 AK 1)."""

    ALL = "alle"
    OVERDUE = "ueberfaellig"
    WEEK = "woche"
    MONTH = "monat"
    INCOMPLETE = "unvollstaendig"
    PLANNED = "eingeplant"
    DECLINED = "abgelehnt"

    @property
    def label(self) -> str:
        """Return the German name of the category."""
        return {
            DueFilter.ALL: "Alle",
            DueFilter.OVERDUE: "Überfällig",
            DueFilter.WEEK: "Diese Woche",
            DueFilter.MONTH: "Diesen Monat",
            DueFilter.INCOMPLETE: "Daten unvollständig",
            DueFilter.PLANNED: "Eingeplant",
            DueFilter.DECLINED: "Abgelehnt",
        }[self]

    def matches(
        self,
        kind: HintKind,
        status: HintStatus,
        due_on: date | None,
        today: date,
    ) -> bool:
        """
        Check whether a hint belongs to the category (US-14 AK 1).

        "Diese Woche" and "Diesen Monat" show open hints that become due
        until Sunday of the current week or until the end of the month;
        overdue hints appear only under "Überfällig". Declined hints
        appear under "Alle" and "Abgelehnt" (US-31).

        input arguments:
        - kind, status, due_on: kind, status and due date of the hint
        - today: reference day
        dependencies:
        - week_end, month_end
        output arguments:
        True if the hint is listed in the category
        """
        is_open = status is HintStatus.OPEN
        if self is DueFilter.ALL:
            return status is not HintStatus.CLOSED
        if self is DueFilter.PLANNED:
            return status is HintStatus.PLANNED
        if self is DueFilter.DECLINED:
            return status is HintStatus.DECLINED
        if self is DueFilter.OVERDUE:
            return is_open and kind is HintKind.OVERDUE
        if self is DueFilter.INCOMPLETE:
            return is_open and kind is HintKind.INCOMPLETE
        limit = week_end(today) if self is DueFilter.WEEK else month_end(today)
        return (
            is_open
            and kind is HintKind.DUE
            and due_on is not None
            and due_on <= limit
        )


@dataclass(frozen=True)
class RuleData:
    """
    Checked content of a recall rule (Recall-Regel, US-16 AK 1).

    attributes:
    - name: name of the measure shown to the practice team
    - measure_code: code that links the rule to performed measures
    - min_age: lower age limit in years
    - max_age: upper age limit in years, or None without upper limit
    - sex: required sex, or None for all persons
    - icd10_prefix: prefix of an open diagnosis the rule requires, or None
    - interval_months: months between two measures, or None if the rule
      is one-time and needs no interval
    - appointment_kind: kind of the appointment booked from a hint
    - one_time: True if the measure is performed once in the age range
    - due_without_prior_event: True if the measure is due without a
      documented prior measure (first due date, GR-20)
    - active: False for deactivated rules, which create no hints
    """

    name: str
    measure_code: str
    min_age: int
    max_age: int | None
    sex: Sex | None
    icd10_prefix: str | None
    interval_months: int | None
    appointment_kind: AppointmentKind
    one_time: bool = False
    due_without_prior_event: bool = False
    active: bool = True


#: Recall rules RR-01 to RR-05 delivered with the application (table 3,
#: codes according to Ä-09).
STANDARD_RULES = (
    RuleData(
        "Gesundheitsuntersuchung (einmalig)",
        "VORS_CHECKUP",
        18,
        34,
        None,
        None,
        None,
        AppointmentKind.CHECKUP,
        one_time=True,
        due_without_prior_event=True,
    ),
    RuleData(
        "Gesundheitsuntersuchung",
        "VORS_CHECKUP",
        35,
        None,
        None,
        None,
        36,
        AppointmentKind.CHECKUP,
        due_without_prior_event=True,
    ),
    RuleData(
        "Tetanus-Auffrischimpfung",
        "IMPF_TETANUS",
        18,
        None,
        None,
        None,
        120,
        AppointmentKind.VACCINATION,
    ),
    RuleData(
        "Grippeschutzimpfung",
        "IMPF_INFLUENZA",
        60,
        None,
        None,
        None,
        12,
        AppointmentKind.VACCINATION,
        due_without_prior_event=True,
    ),
    RuleData(
        "Diabetes-Kontrolle",
        "KONTR_DIABETES",
        0,
        None,
        None,
        "E11",
        3,
        AppointmentKind.FOLLOW_UP,
        due_without_prior_event=True,
    ),
)


@dataclass(frozen=True)
class PersonFacts:
    """
    Data of one person the recall check needs (figure 2).

    attributes:
    - birth_date: date of birth
    - sex: sex
    - diagnoses: ICD-10 code and day of every open diagnosis
    - last_measures: day of the latest performed measure per code
    """

    birth_date: date
    sex: Sex
    diagnoses: tuple[tuple[str, date], ...] = ()
    last_measures: dict[str, date] = field(default_factory=dict)


@dataclass(frozen=True)
class Assessment:
    """
    Result of one recall rule for one person.

    attributes:
    - kind: kind of the hint, or None if the rule applies but needs no
      hint (one-time measure done, or due date after the lead time)
    - due_on: due date, or None if it cannot be determined
    - reason: German explanation from rule, prior event and interval,
      or from the missing data (GR-21)
    """

    kind: HintKind | None
    due_on: date | None
    reason: str


#: Wording of the prior event per kind of appointment: latest event,
#: missing event, and the phrase used in the sentence of a rule.
_EVENTS = {
    AppointmentKind.CHECKUP: (
        "Letzter Check-up",
        "Kein Check-up",
        "dem letzten dokumentierten Check-up",
    ),
    AppointmentKind.VACCINATION: (
        "Letzte Impfung",
        "Keine Impfung",
        "der letzten dokumentierten Impfung",
    ),
    AppointmentKind.FOLLOW_UP: (
        "Letzte Kontrolle",
        "Keine Kontrolle",
        "der letzten dokumentierten Kontrolle",
    ),
    AppointmentKind.PREVENTION: (
        "Letzte Vorsorge",
        "Keine Vorsorge",
        "der letzten dokumentierten Vorsorge",
    ),
    AppointmentKind.ACUTE: (
        "Letzte Maßnahme",
        "Keine Maßnahme",
        "der letzten dokumentierten Maßnahme",
    ),
}


def add_months(start: date, months: int) -> date:
    """
    Add a number of months to a day.

    If the day does not exist in the target month (e.g. the 31st), the
    last day of that month is used instead.

    input arguments:
    - start: day to start from
    - months: number of months to add
    dependencies:
    - none
    output arguments:
    The shifted day (date)
    """
    years, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + years, month_index + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(start.day, last_day))


def full_months(earlier: date, later: date) -> int:
    """
    Count the full months between two days.

    input arguments:
    - earlier: first day
    - later: second day, not before the first one
    dependencies:
    - add_months
    output arguments:
    Number of full months (int)
    """
    months = (later.year - earlier.year) * 12 + later.month - earlier.month
    if months > 0 and add_months(earlier, months) > later:
        months -= 1
    return months


def reaches_age(birth_date: date, years: int) -> date:
    """
    Return the day on which a person reaches an age.

    input arguments:
    - birth_date: date of birth
    - years: age in years
    dependencies:
    - add_months
    output arguments:
    Birthday of that age (date); 28 February for persons born on
    29 February in years without leap day
    """
    return add_months(birth_date, 12 * years)


def months_text(months: int) -> str:
    """
    Name a number of months, e.g. "1 Monat" or "36 Monate".

    input arguments:
    - months: number of months
    dependencies:
    - none
    output arguments:
    German text (str)
    """
    return f"{months} Monat" if months == 1 else f"{months} Monate"


def _trigger(rule: RuleData, person: PersonFacts) -> tuple[str, date] | None:
    """
    Find the earliest open diagnosis that matches the rule (GR-19).

    input arguments:
    - rule: recall rule with ICD-10 prefix
    - person: facts of the person
    dependencies:
    - none
    output arguments:
    Code and day of the diagnosis, or None without matching diagnosis
    """
    matching = [
        (diagnosed_on, code)
        for code, diagnosed_on in person.diagnoses
        if code.upper().startswith(rule.icd10_prefix or "")
    ]
    if not matching:
        return None
    diagnosed_on, code = min(matching)
    return code, diagnosed_on


def is_applicable(rule: RuleData, person: PersonFacts, today: date) -> bool:
    """
    Check whether a recall rule applies to a person (GR-19).

    input arguments:
    - rule: recall rule
    - person: facts of the person
    - today: reference day
    dependencies:
    - age_on, _trigger
    output arguments:
    True if age, sex and, if required, an open diagnosis match
    """
    age = age_on(person.birth_date, today)
    if age < rule.min_age:
        return False
    if rule.max_age is not None and age > rule.max_age:
        return False
    if rule.sex is not None and person.sex is not rule.sex:
        return False
    return not rule.icd10_prefix or _trigger(rule, person) is not None


def assess(
    rule: RuleData, person: PersonFacts, today: date
) -> Assessment | None:
    """
    Assess one recall rule for one person (GR-19 to GR-22, figure 2).

    The due date is the day of the latest matching measure plus the
    interval, at the earliest the day the person reaches the lower age
    limit. Without prior event and with an allowed first due date, it
    is the day of the triggering diagnosis plus the interval for rules
    with a diagnosis, otherwise the day of reaching the age limit.

    input arguments:
    - rule: recall rule
    - person: facts of the person
    - today: reference day
    dependencies:
    - is_applicable, add_months, reaches_age, _trigger, months_text
    output arguments:
    None if the rule does not apply, otherwise the assessment
    """
    if not is_applicable(rule, person, today):
        return None
    latest, missing, _ = _EVENTS[rule.appointment_kind]
    interval = rule.interval_months or 0
    from_age = reaches_age(person.birth_date, rule.min_age)
    last = person.last_measures.get(rule.measure_code)
    if last is not None:
        if rule.one_time:
            return Assessment(
                None, None, f"{latest} {last:%d.%m.%Y}; einmalig, erledigt"
            )
        start = add_months(last, interval)
        reason = f"{latest} {last:%d.%m.%Y}, Intervall {months_text(interval)}"
    elif not rule.due_without_prior_event:
        advice = (
            "Impfpass prüfen und nachtragen."
            if rule.measure_code.startswith(VACCINATION_PREFIX)
            else "Vorbefunde prüfen und nachtragen."
        )
        return Assessment(
            HintKind.INCOMPLETE, None, f"{missing} dokumentiert. {advice}"
        )
    elif rule.icd10_prefix:
        code, diagnosed_on = _trigger(rule, person)
        start = add_months(diagnosed_on, interval)
        reason = (
            f"{missing} dokumentiert; Diagnose {code} seit "
            f"{diagnosed_on:%d.%m.%Y}, Intervall {months_text(interval)}"
        )
    else:
        start = from_age
        reason = f"{missing} dokumentiert" + (
            f"; fällig ab {rule.min_age} Jahren" if rule.min_age else ""
        )
    due = max(start, from_age)
    if due > start:
        reason += f", frühestens mit {rule.min_age} Jahren"
    if due > today + timedelta(days=LEAD_DAYS):
        return Assessment(None, due, reason)
    kind = HintKind.OVERDUE if due < today else HintKind.DUE
    return Assessment(kind, due, reason)


def hint_status(kind: HintKind, planned: bool, declined: bool) -> HintStatus:
    """
    Decide the status of a hint that is not closed (GR-23, GR-35).

    A planned appointment comes first; a refusal lets only due and
    overdue hints rest, because incomplete data have to be completed
    in any case.

    input arguments:
    - kind: kind of the hint
    - planned: True if an appointment booked from the hint is planned
      and lies in the future
    - declined: True if a refusal of the measure applies
    dependencies:
    - none
    output arguments:
    Status of the hint (HintStatus)
    """
    if planned:
        return HintStatus.PLANNED
    if declined and kind is not HintKind.INCOMPLETE:
        return HintStatus.DECLINED
    return HintStatus.OPEN


def distance_text(due_on: date, today: date) -> str:
    """
    Describe the distance between due date and reference day (GR-27).

    Below two full months the distance is given in days, otherwise in
    full months; one day or month takes the singular, the reference day
    itself "heute".

    input arguments:
    - due_on: due date
    - today: reference day
    dependencies:
    - full_months
    output arguments:
    Text such as "seit 19 Monaten", "in 26 Tagen" or "heute"
    """
    if due_on == today:
        return "heute"
    earlier, later = sorted((due_on, today))
    months = full_months(earlier, later)
    if months < 2:
        count, singular, plural = (later - earlier).days, "Tag", "Tagen"
    else:
        count, singular, plural = months, "Monat", "Monaten"
    word = singular if count == 1 else plural
    return f"{'seit' if due_on < today else 'in'} {count} {word}"


def week_end(today: date) -> date:
    """
    Return Sunday of the current week.

    input arguments:
    - today: reference day
    dependencies:
    - none
    output arguments:
    Sunday of the week of the reference day (date)
    """
    return today + timedelta(days=6 - today.weekday())


def month_end(today: date) -> date:
    """
    Return the last day of the current month.

    input arguments:
    - today: reference day
    dependencies:
    - none
    output arguments:
    Last day of the month of the reference day (date)
    """
    return today.replace(day=calendar.monthrange(today.year, today.month)[1])


@dataclass(frozen=True)
class Preview:
    """
    Number of persons a rule affects (D12, "Auswirkung bei Speichern").

    The administration sees only numbers, never contents of records.

    attributes:
    - applicable: persons the rule applies to
    - overdue, due, incomplete: persons with a hint of that kind
    """

    applicable: int
    overdue: int
    due: int
    incomplete: int

    @property
    def without_hint(self) -> int:
        """Return the persons the rule applies to without a hint."""
        return self.applicable - self.overdue - self.due - self.incomplete


def preview(
    rule: RuleData, persons: Iterable[PersonFacts], today: date
) -> Preview:
    """
    Count the persons a rule would affect (D12).

    input arguments:
    - rule: recall rule as entered
    - persons: facts of all persons
    - today: reference day
    dependencies:
    - assess
    output arguments:
    Numbers of persons (Preview)
    """
    counts = {kind: 0 for kind in HintKind}
    applicable = 0
    for person in persons:
        result = assess(rule, person, today)
        if result is None:
            continue
        applicable += 1
        if result.kind is not None:
            counts[result.kind] += 1
    return Preview(
        applicable,
        counts[HintKind.OVERDUE],
        counts[HintKind.DUE],
        counts[HintKind.INCOMPLETE],
    )


def _whole_number(text: str) -> int | None:
    """
    Read a non-negative whole number.

    input arguments:
    - text: text as entered
    dependencies:
    - none
    output arguments:
    The number, or None if the text is no whole number
    """
    return int(text) if text.isdigit() else None


def _check_ages(entered: dict[str, str], errors: dict) -> tuple:
    """
    Check the age limits of a recall rule (GR-24, D12).

    input arguments:
    - entered: form values min_age and max_age
    - errors: dictionary that receives messages per field
    dependencies:
    - _whole_number
    output arguments:
    Lower and upper limit (tuple); the upper one None without limit
    """
    min_text = entered.get("min_age", "").strip()
    min_age = _whole_number(min_text)
    if not min_text:
        errors["min_age"] = MSG_REQUIRED
    elif min_age is None or min_age > MAX_AGE_YEARS:
        errors["min_age"] = MSG_LIMITS
        min_age = None
    max_text = entered.get("max_age", "").strip()
    max_age = _whole_number(max_text) if max_text else None
    if max_text and (max_age is None or max_age > MAX_AGE_YEARS):
        errors["max_age"] = MSG_LIMITS
    elif max_age is not None and min_age is not None and min_age > max_age:
        errors["max_age"] = MSG_LIMITS
    return min_age, max_age


def check_rule(
    entered: dict[str, str],
) -> tuple[RuleData | None, dict[str, str]]:
    """
    Check a recall rule entered in the rule administration (D12, GR-24).

    input arguments:
    - entered: form values name, measure_code, min_age, max_age, sex,
      icd10_prefix, interval_months, appointment_kind and the check
      boxes one_time, due_without_prior_event and active ("1" if set)
    dependencies:
    - check_text, check_code_format, _check_ages, _whole_number
    output arguments:
    Checked rule and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    name = check_text(entered.get("name", ""), "name", errors)
    code = check_code_format(entered.get("measure_code", ""), errors)
    min_age, max_age = _check_ages(entered, errors)
    sex_text = entered.get("sex", "")
    sex = Sex(sex_text) if sex_text in {item.value for item in Sex} else None
    if sex_text and sex is None:
        errors["sex"] = MSG_REQUIRED
    prefix = entered.get("icd10_prefix", "").strip().upper() or None
    if prefix is not None and not _PREFIX.fullmatch(prefix):
        errors["icd10_prefix"] = MSG_PREFIX
    one_time = entered.get("one_time") == "1"
    interval_text = entered.get("interval_months", "").strip()
    interval = _whole_number(interval_text) if interval_text else None
    if interval_text and (
        interval is None or not MIN_INTERVAL <= interval <= MAX_INTERVAL
    ):
        errors["interval_months"] = MSG_LIMITS
    elif interval is None and not one_time:
        errors["interval_months"] = MSG_REQUIRED
    kind_text = entered.get("appointment_kind", "")
    kinds = {item.value for item in AppointmentKind}
    kind = AppointmentKind(kind_text) if kind_text in kinds else None
    if kind is None:
        errors["appointment_kind"] = MSG_REQUIRED
    if errors:
        return None, errors
    return (
        RuleData(
            name=name,
            measure_code=code,
            min_age=min_age,
            max_age=max_age,
            sex=sex,
            icd10_prefix=prefix,
            interval_months=interval,
            appointment_kind=kind,
            one_time=one_time,
            due_without_prior_event=entered.get("due_without_prior_event")
            == "1",
            active=entered.get("active") == "1",
        ),
        {},
    )


def age_text(rule: RuleData) -> str:
    """
    Describe the age range of a rule, e.g. "18–34 Jahre".

    input arguments:
    - rule: recall rule
    dependencies:
    - none
    output arguments:
    German text (str)
    """
    if rule.max_age is None:
        return f"ab {rule.min_age} Jahren" if rule.min_age else "jedes Alter"
    if not rule.min_age:
        return f"bis {rule.max_age} Jahre"
    return f"{rule.min_age}–{rule.max_age} Jahre"


def condition_text(rule: RuleData) -> str:
    """
    Summarize the conditions of a rule for the list of rules (D12).

    input arguments:
    - rule: recall rule
    dependencies:
    - age_text
    output arguments:
    Text such as "ab 18 Jahren" or "jedes Alter, offene Diagnose E11"
    """
    parts = [age_text(rule)]
    if rule.sex is not None:
        parts.append(rule.sex.label)
    if rule.icd10_prefix:
        parts.append(f"offene Diagnose {rule.icd10_prefix}")
    return ", ".join(parts)


def interval_text(rule: RuleData) -> str:
    """
    Describe the interval of a rule, e.g. "120 Monate" or "einmalig".

    input arguments:
    - rule: recall rule
    dependencies:
    - months_text
    output arguments:
    German text (str)
    """
    if rule.one_time:
        return "einmalig"
    return months_text(rule.interval_months or 0)


def rule_sentence(rule: RuleData) -> list[tuple[str, str]]:
    """
    Express a recall rule as one German sentence (D12).

    The sentence makes the meaning of a rule clear without knowing the
    single fields. It is returned in parts so that values can be
    emphasized.

    input arguments:
    - rule: recall rule
    dependencies:
    - months_text
    output arguments:
    Parts of the sentence as pairs of text and kind ("", "value" or
    "code"), in reading order (list)
    """
    _, _, event = _EVENTS[rule.appointment_kind]
    parts = [("Für alle Personen", "")]
    if rule.sex is not None:
        parts += [(" mit Geschlecht ", ""), (rule.sex.label, "value")]
    if rule.min_age and rule.max_age is not None:
        age = f"im Alter von {rule.min_age} bis {rule.max_age} Jahren"
    elif rule.min_age:
        age = f"ab {rule.min_age} Jahren"
    elif rule.max_age is not None:
        age = f"bis {rule.max_age} Jahre"
    else:
        age = None
    if age:
        parts += [(" ", ""), (age, "value")]
    if rule.icd10_prefix:
        parts += [(" mit offener Diagnose ", ""), (rule.icd10_prefix, "code")]
    parts += [
        (" ist die Maßnahme ", ""),
        (rule.measure_code, "code"),
        (" ", ""),
    ]
    if rule.one_time:
        parts += [("einmalig", "value"), (" fällig.", "")]
    else:
        interval = months_text(rule.interval_months or 0)
        parts += [(interval, "value"), (f" nach {event} fällig.", "")]
    if not rule.due_without_prior_event:
        missing = (
            "eine Vorimpfung"
            if rule.measure_code.startswith(VACCINATION_PREFIX)
            else "ein Vorereignis"
        )
        parts.append(
            (
                f" Fehlt {missing}, entsteht der Hinweis "
                "„Daten unvollständig“.",
                "",
            )
        )
    elif rule.icd10_prefix:
        after = (
            f"{months_text(rule.interval_months)} nach"
            if rule.interval_months
            else "mit"
        )
        parts.append(
            (
                f" Ohne Vorereignis ist sie {after} Feststellung der "
                "Diagnose fällig.",
                "",
            )
        )
    elif rule.min_age:
        parts.append(
            (
                " Ohne Vorereignis ist sie ab Erreichen der "
                "Altersgrenze fällig.",
                "",
            )
        )
    else:
        parts.append((" Ohne Vorereignis ist sie sofort fällig.", ""))
    if not rule.active:
        parts.append(
            (" Die Regel ist deaktiviert und erzeugt keine Hinweise.", "")
        )
    return parts
