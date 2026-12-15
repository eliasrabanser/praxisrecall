"""
Recall check against the database (specification 3.1, figure 2).

run_check() loads the facts of the persons with a few queries, lets the
domain rules assess every active rule and stores the results as recall
hints: per person and rule at most one hint that is not closed, which
is updated instead of duplicated (GR-33). Hints whose basis has gone
are closed. The function runs inside a writing unit of work, so checks
started by several workstations at the same time are serialized; the
overview of due measures calls it in batches of persons (AE-41).

A documented refusal lets the due or overdue hint of its measure rest
with the status "abgelehnt" until the follow-up (US-31, GR-35); the hint
keeps a link to the refusal, as a planned hint does to its appointment.

The module also builds the views of stored hints, counts the overdue
hints for the navigation (GR-28) and links a hint with an appointment
booked from it (GR-23).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import func, select

from praxisrecall.domain.appointments import AppointmentKind, AppointmentStatus
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.patients import age_on
from praxisrecall.domain.recall import (
    HintKind,
    HintStatus,
    PersonFacts,
    RuleData,
    assess,
    distance_text,
    hint_status,
)
from praxisrecall.domain.refusals import RefusalState, refusal_state
from praxisrecall.persistence.models import (
    Appointment,
    Diagnosis,
    MeasureRefusal,
    Patient,
    PerformedMeasure,
    RecallHint,
    RecallRule,
)


def rule_data(rule: RecallRule) -> RuleData:
    """
    Convert a stored recall rule into the data the domain assesses.

    input arguments:
    - rule: stored recall rule
    dependencies:
    - none
    output arguments:
    Content of the rule (RuleData)
    """
    return RuleData(
        name=rule.name,
        measure_code=rule.measure_code,
        min_age=rule.min_age,
        max_age=rule.max_age,
        sex=rule.sex,
        icd10_prefix=rule.icd10_prefix,
        interval_months=rule.interval_months,
        appointment_kind=rule.appointment_kind,
        one_time=rule.one_time,
        due_without_prior_event=rule.due_without_prior_event,
        active=rule.active,
    )


def load_facts(
    session, patient_ids: list[int] | None = None
) -> dict[int, PersonFacts]:
    """
    Load the facts the recall check needs (figure 2).

    Three queries read the persons, their open diagnoses and the day of
    the latest measure per code, independent of the number of persons.

    input arguments:
    - session: session of the running unit of work
    - patient_ids: persons to load, or None for all
    dependencies:
    - none
    output arguments:
    Facts per primary key of the patient (dict)
    """
    persons = select(Patient.id, Patient.birth_date, Patient.sex)
    diagnoses = select(
        Diagnosis.patient_id, Diagnosis.icd10_code, Diagnosis.diagnosed_on
    ).where(Diagnosis.closed_on.is_(None))
    measures = select(
        PerformedMeasure.patient_id,
        PerformedMeasure.measure_code,
        func.max(PerformedMeasure.performed_on),
    ).group_by(PerformedMeasure.patient_id, PerformedMeasure.measure_code)
    if patient_ids is not None:
        persons = persons.where(Patient.id.in_(patient_ids))
        diagnoses = diagnoses.where(Diagnosis.patient_id.in_(patient_ids))
        measures = measures.where(PerformedMeasure.patient_id.in_(patient_ids))
    open_diagnoses = defaultdict(list)
    for patient_id, code, diagnosed_on in session.execute(diagnoses):
        open_diagnoses[patient_id].append((code, diagnosed_on))
    latest = defaultdict(dict)
    for patient_id, code, performed_on in session.execute(measures):
        latest[patient_id][code] = performed_on
    return {
        patient_id: PersonFacts(
            birth_date=birth_date,
            sex=sex,
            diagnoses=tuple(open_diagnoses[patient_id]),
            last_measures=latest[patient_id],
        )
        for patient_id, birth_date, sex in session.execute(persons)
    }


def load_refusals(
    session,
    facts: dict[int, PersonFacts],
    today: date,
    patient_ids: list[int] | None = None,
) -> dict[tuple[int, str], MeasureRefusal]:
    """
    Load the refusals that apply on the reference day (GR-35).

    Refusals that are withdrawn or whose follow-up has come are left out
    by the query; a refusal followed by the measure itself ends as well.
    Of several refusals of one measure the one with the latest follow-up
    counts.

    input arguments:
    - session: session of the running unit of work
    - facts: facts of the persons with their latest measures
    - today: reference day (local)
    - patient_ids: persons to load, or None for all
    dependencies:
    - refusal_state
    output arguments:
    Applying refusal per primary key of the patient and measure code
    (dict)
    """
    query = select(MeasureRefusal).where(
        MeasureRefusal.withdrawn_on.is_(None),
        MeasureRefusal.follow_up_on > today,
    )
    if patient_ids is not None:
        query = query.where(MeasureRefusal.patient_id.in_(patient_ids))
    applying: dict[tuple[int, str], MeasureRefusal] = {}
    for refusal in session.scalars(query.order_by(MeasureRefusal.id)):
        person = facts.get(refusal.patient_id)
        performed = (
            person.last_measures.get(refusal.measure_code) if person else None
        )
        state = refusal_state(
            refusal.refused_on,
            refusal.follow_up_on,
            refusal.withdrawn_on,
            performed,
            today,
        )
        if state is not RefusalState.ACTIVE:
            continue
        key = (refusal.patient_id, refusal.measure_code)
        known = applying.get(key)
        if known is None or refusal.follow_up_on >= known.follow_up_on:
            applying[key] = refusal
    return applying


@dataclass(frozen=True)
class CheckResult:
    """
    Summary of a recall check (header of D09).

    attributes:
    - checked_at: point in time of the check (UTC)
    - active_rules: number of active rules
    """

    checked_at: datetime
    active_rules: int


def _close(hint: RecallHint, now: datetime) -> None:
    """
    Close a hint whose basis has gone (figure 2).

    input arguments:
    - hint: stored hint that is not closed
    - now: current point in time (UTC)
    dependencies:
    - none
    output arguments:
    none
    """
    hint.status = HintStatus.CLOSED
    hint.closed_at = now


def run_check(
    session,
    today: date,
    now: datetime,
    patient_ids: list[int] | None = None,
) -> CheckResult:
    """
    Run the recall check and store its hints (specification 3.1).

    For every person and active rule the domain assesses the rule. A
    hint that is due or overdue is planned while the appointment booked
    from it is planned and lies in the future (GR-23), declined while a
    refusal of its measure applies (GR-35), and open otherwise. Hints of
    rules that no longer apply, are done, are deactivated or lie beyond
    the lead time are closed.

    input arguments:
    - session: session of the running writing unit of work
    - today: reference day (local)
    - now: current point in time (UTC)
    - patient_ids: persons to check, or None for all (D09)
    dependencies:
    - load_facts, load_refusals, rule_data, assess, hint_status, _close
    output arguments:
    Summary of the check (CheckResult)
    """
    rules = [
        (rule.id, rule_data(rule))
        for rule in session.scalars(
            select(RecallRule).where(RecallRule.active).order_by(RecallRule.id)
        )
    ]
    facts = load_facts(session, patient_ids)
    refusals = load_refusals(session, facts, today, patient_ids)
    stored = select(RecallHint).where(RecallHint.status != HintStatus.CLOSED)
    if patient_ids is not None:
        stored = stored.where(RecallHint.patient_id.in_(patient_ids))
    existing = {
        (hint.patient_id, hint.rule_id): hint
        for hint in session.scalars(stored)
    }
    linked = [hint.appointment_id for hint in existing.values()]
    appointments = {
        entry.id: entry
        for entry in session.scalars(
            select(Appointment).where(
                Appointment.id.in_([key for key in linked if key])
            )
        )
    }
    for patient_id, person in facts.items():
        for rule_id, rule in rules:
            result = assess(rule, person, today)
            hint = existing.pop((patient_id, rule_id), None)
            if result is None or result.kind is None:
                if hint is not None:
                    _close(hint, now)
                continue
            booked = appointments.get(hint.appointment_id) if hint else None
            planned = (
                result.kind is not HintKind.INCOMPLETE
                and booked is not None
                and booked.status is AppointmentStatus.PLANNED
                and booked.starts_at > now
            )
            refusal = refusals.get((patient_id, rule.measure_code))
            status = hint_status(result.kind, planned, refusal is not None)
            if hint is None:
                hint = RecallHint(
                    patient_id=patient_id,
                    rule_id=rule_id,
                    created_at=now,
                )
                session.add(hint)
            values = {
                "kind": result.kind,
                "status": status,
                "due_on": result.due_on,
                "reason": result.reason,
                "appointment_id": booked.id if planned else None,
                "refusal_id": refusal.id
                if status is HintStatus.DECLINED
                else None,
            }
            for name, value in values.items():
                if getattr(hint, name) != value:
                    setattr(hint, name, value)
    for hint in existing.values():
        _close(hint, now)
    session.flush()
    return CheckResult(now, len(rules))


@dataclass(frozen=True)
class HintView:
    """
    Recall hint as shown in D04 and D09.

    attributes:
    - id: primary key of the hint
    - patient_id, patient_name, age: person ("Berger, Anna", age today)
    - rule_id, rule_key, rule_name: rule ("RR-03", name of the measure)
    - measure_code: code of the measure
    - appointment_kind: kind of appointment booked from the hint
    - kind, status: kind and status of the hint
    - due_on: due date, or None for incomplete data
    - reason: explanation from rule, prior event and interval
    - distance: distance to the reference day (GR-27), or None
    - appointment_start: local beginning of the booked appointment
    - refused_on, follow_up_on: day of the refusal and of the follow-up
      of a declined hint (GR-35), otherwise None
    """

    id: int
    patient_id: int
    patient_name: str
    age: int
    rule_id: int
    rule_key: str
    rule_name: str
    measure_code: str
    appointment_kind: AppointmentKind
    kind: HintKind
    status: HintStatus
    due_on: date | None
    reason: str
    distance: str | None
    appointment_start: datetime | None
    refused_on: date | None = None
    follow_up_on: date | None = None

    @property
    def bookable(self) -> bool:
        """Return True if an appointment can be booked from the hint."""
        return (
            self.status is HintStatus.OPEN
            and self.kind is not HintKind.INCOMPLETE
        )

    @property
    def declinable(self) -> bool:
        """Return True if a refusal can be documented for the hint."""
        return self.bookable

    @property
    def marker(self) -> str:
        """Return the symbol: over, due, plan, declined or gap."""
        if self.status is HintStatus.PLANNED:
            return "plan"
        if self.status is HintStatus.DECLINED:
            return "declined"
        return {
            HintKind.OVERDUE: "over",
            HintKind.DUE: "due",
            HintKind.INCOMPLETE: "gap",
        }[self.kind]

    @property
    def label(self) -> str:
        """Return the German name of kind or status."""
        if self.status in (HintStatus.PLANNED, HintStatus.DECLINED):
            return self.status.label
        return self.kind.label

    @property
    def order(self) -> tuple:
        """
        Return the position in lists sorted by due date (figure 2).

        Open hints with a due date come first, then incomplete data,
        planned hints and finally declined hints, each by due date and
        name; declined hints by their follow-up (GR-35).
        """
        if self.status is HintStatus.DECLINED:
            return 3, self.follow_up_on or date.max, self.patient_name
        if self.status is HintStatus.PLANNED:
            group = 2
        else:
            group = 1 if self.kind is HintKind.INCOMPLETE else 0
        return group, self.due_on or date.max, self.patient_name


def hint_views(
    session, today: date, patient_id: int | None = None
) -> list[HintView]:
    """
    List the hints that are not closed, sorted by due date.

    input arguments:
    - session: session of the running unit of work
    - today: reference day (local)
    - patient_id: person whose hints are listed, or None for all
    dependencies:
    - distance_text, age_on, to_local
    output arguments:
    Views of the hints (list)
    """
    query = (
        select(
            RecallHint,
            Patient,
            RecallRule,
            Appointment.starts_at,
            MeasureRefusal.refused_on,
            MeasureRefusal.follow_up_on,
        )
        .join(Patient, RecallHint.patient_id == Patient.id)
        .join(RecallRule, RecallHint.rule_id == RecallRule.id)
        .outerjoin(Appointment, RecallHint.appointment_id == Appointment.id)
        .outerjoin(MeasureRefusal, RecallHint.refusal_id == MeasureRefusal.id)
        .where(RecallHint.status != HintStatus.CLOSED)
    )
    if patient_id is not None:
        query = query.where(RecallHint.patient_id == patient_id)
    views = []
    for row in session.execute(query):
        hint, patient, rule, starts_at, refused_on, follow_up_on = row
        declined = hint.status is HintStatus.DECLINED
        views.append(
            HintView(
                id=hint.id,
                patient_id=patient.id,
                patient_name=f"{patient.last_name}, {patient.first_name}",
                age=age_on(patient.birth_date, today),
                rule_id=rule.id,
                rule_key=rule.key,
                rule_name=rule.name,
                measure_code=rule.measure_code,
                appointment_kind=rule.appointment_kind,
                kind=hint.kind,
                status=hint.status,
                due_on=hint.due_on,
                reason=hint.reason,
                distance=(
                    distance_text(hint.due_on, today)
                    if hint.due_on is not None
                    and hint.status is HintStatus.OPEN
                    else None
                ),
                appointment_start=(
                    to_local(starts_at).replace(tzinfo=None)
                    if starts_at is not None
                    and hint.status is HintStatus.PLANNED
                    else None
                ),
                refused_on=refused_on if declined else None,
                follow_up_on=follow_up_on if declined else None,
            )
        )
    return sorted(views, key=lambda view: view.order)


def overdue_count(session) -> int:
    """
    Count the open overdue hints for the navigation (GR-28).

    The count rests on the stored hints and starts no check, so that
    every page stays fast (NFA-15); planned and declined hints do not
    count (GR-35).

    input arguments:
    - session: session of the running unit of work
    dependencies:
    - none
    output arguments:
    Number of open overdue hints (int)
    """
    return session.scalar(
        select(func.count(RecallHint.id)).where(
            RecallHint.status == HintStatus.OPEN,
            RecallHint.kind == HintKind.OVERDUE,
        )
    )


@dataclass(frozen=True)
class BookingHint:
    """
    Hint an appointment is booked from (D08, US-15).

    attributes:
    - id: primary key of the hint
    - patient_id: person, preset and read-only in D08
    - kind: kind of appointment, preset and read-only in D08
    - rule_key, rule_name: rule of the hint
    - hint_kind: due or overdue
    - due_on: due date
    """

    id: int
    patient_id: int
    kind: AppointmentKind
    rule_key: str
    rule_name: str
    hint_kind: HintKind
    due_on: date | None


def booking_hint(session, hint_id: int) -> BookingHint | None:
    """
    Load an open hint an appointment can be booked from (US-15).

    input arguments:
    - session: session of the running unit of work
    - hint_id: primary key of the hint
    dependencies:
    - none
    output arguments:
    The hint, or None if it does not exist, is not open or concerns
    incomplete data
    """
    hint = session.get(RecallHint, hint_id)
    if (
        hint is None
        or hint.status is not HintStatus.OPEN
        or hint.kind is HintKind.INCOMPLETE
    ):
        return None
    return BookingHint(
        id=hint.id,
        patient_id=hint.patient_id,
        kind=hint.rule.appointment_kind,
        rule_key=hint.rule.key,
        rule_name=hint.rule.name,
        hint_kind=hint.kind,
        due_on=hint.due_on,
    )


def link_hint(session, hint_id: int, appointment: Appointment) -> bool:
    """
    Link a hint with the appointment booked from it (US-15 AK 2, GR-23).

    The hint is planned from now on; the next check opens it again if
    the appointment is cancelled or has passed without the measure.

    input arguments:
    - session: session of the running writing unit of work
    - hint_id: primary key of the hint
    - appointment: appointment just booked (flushed)
    dependencies:
    - booking_hint
    output arguments:
    True if the hint was linked, False if it no longer fits
    """
    hint = booking_hint(session, hint_id)
    if (
        hint is None
        or hint.patient_id != appointment.patient_id
        or hint.kind is not appointment.kind
    ):
        return False
    stored = session.get(RecallHint, hint_id)
    stored.appointment_id = appointment.id
    stored.status = HintStatus.PLANNED
    return True
