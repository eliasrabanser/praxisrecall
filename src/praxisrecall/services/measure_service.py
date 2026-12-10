"""
Vaccinations, preventive examinations and refusals of the record.

Implements US-10 and US-11 with dialog D05. Both kinds are performed
measures with a measure code that links them to the recall rules. The
recall check after saving (GR-12) follows with the recall engine
(US-14). A doctor documents from a due or overdue hint that the person
refused the measure after being informed (US-31); the refusal is listed
with the vaccinations or examinations, depending on its code.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.measures import (
    VACCINATION_PREFIX,
    check_exam,
    check_vaccination,
    measure_label,
    suggestions,
)
from praxisrecall.domain.recall import HintKind, HintStatus
from praxisrecall.domain.refusals import (
    RefusalState,
    check_refusal,
    default_follow_up,
    refusal_state,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    MeasureRefusal,
    PreventiveExam,
    RecallHint,
    UserAccount,
    Vaccination,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.record_base import (
    RecordServiceBase,
    Register,
    snapshot,
)
from praxisrecall.services.rule_service import rule_measure_names

#: Kinds of entries in the change history.
ENTITY_VACCINATION = "vaccination"
ENTITY_EXAM = "exam"
ENTITY_REFUSAL = "refusal"

MSG_HINT_NOT_OPEN = (
    "Zu diesem Hinweis lässt sich keine Ablehnung dokumentieren, weil er "
    "nicht mehr offen ist. Bitte die fälligen Maßnahmen prüfen."
)


@dataclass(frozen=True)
class VaccinationView:
    """
    Vaccination as shown in the record (US-10).

    attributes:
    - id, measure_code, performed_on, vaccine, batch_number,
      vaccinated_by_id, external_source: stored values
    - measure_name: German name of the measure
    - responsible: responsible doctor or external place
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measure_code: str
    measure_name: str
    performed_on: date
    vaccine: str
    batch_number: str | None
    vaccinated_by_id: int | None
    external_source: str | None
    responsible: str
    version: int


@dataclass(frozen=True)
class ExamView:
    """
    Examination as shown in the record (US-11).

    attributes:
    - id, measure_code, performed_on, result: stored values
    - measure_name: German name of the measure
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measure_code: str
    measure_name: str
    performed_on: date
    result: str
    version: int


@dataclass(frozen=True)
class RefusalView:
    """
    Refusal of a measure as shown in the record (US-31).

    attributes:
    - id, measure_code, refused_on, follow_up_on, explanation,
      withdrawn_on: stored values
    - measure_name: German name of the measure
    - informed_by: doctor who informed the person
    - state: state of the refusal today (GR-35)
    - performed_on: latest performed measure of the code, or None
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measure_code: str
    measure_name: str
    refused_on: date
    follow_up_on: date
    explanation: str
    informed_by: str
    withdrawn_on: date | None
    state: RefusalState
    performed_on: date | None
    version: int


@dataclass(frozen=True)
class RefusalSource:
    """
    Hint a refusal is documented for (D04, US-31).

    attributes:
    - hint_id: primary key of the hint
    - rule_key, rule_name: rule of the hint
    - measure_code, measure_name: refused measure
    - kind: due or overdue
    - due_on: due date of the hint
    - follow_up_on: preset follow-up day (GR-36)
    """

    hint_id: int
    rule_key: str
    rule_name: str
    measure_code: str
    measure_name: str
    kind: HintKind
    due_on: date | None
    follow_up_on: date


@dataclass(frozen=True)
class MeasureRegister(Register):
    """
    Register of vaccinations or examinations with their refusals.

    attributes:
    - refusals: refusals of measures of the register, newest first
    """

    refusals: list = field(default_factory=list)


def refusal_view(
    entry: MeasureRefusal,
    today: date,
    performed_on: date | None,
    names: Mapping[str, str] | None = None,
) -> RefusalView:
    """
    Convert a stored refusal into its view.

    input arguments:
    - entry: stored refusal with informing doctor
    - today: current day
    - performed_on: latest performed measure of the code, or None
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - measure_label, refusal_state
    output arguments:
    View of the refusal (RefusalView)
    """
    return RefusalView(
        id=entry.id,
        measure_code=entry.measure_code,
        measure_name=measure_label(entry.measure_code, names),
        refused_on=entry.refused_on,
        follow_up_on=entry.follow_up_on,
        explanation=entry.explanation,
        informed_by=entry.informed_by.display_name,
        withdrawn_on=entry.withdrawn_on,
        state=refusal_state(
            entry.refused_on,
            entry.follow_up_on,
            entry.withdrawn_on,
            performed_on,
            today,
        ),
        performed_on=performed_on,
        version=entry.version,
    )


def _refusal_views(
    refusals, measures, vaccination: bool, today: date, names
) -> list[RefusalView]:
    """
    List the refusals that belong to a register, newest first.

    input arguments:
    - refusals: stored refusals of the person
    - measures: performed measures of the register
    - vaccination: True for the register of vaccinations
    - today: current day
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - refusal_view
    output arguments:
    Views of the refusals (list)
    """
    latest: dict[str, date] = {}
    for measure in measures:
        known = latest.get(measure.measure_code)
        if known is None or measure.performed_on > known:
            latest[measure.measure_code] = measure.performed_on
    views = [
        refusal_view(entry, today, latest.get(entry.measure_code), names)
        for entry in refusals
        if entry.measure_code.startswith(VACCINATION_PREFIX) == vaccination
    ]
    return sorted(
        views, key=lambda view: (view.refused_on, view.id), reverse=True
    )


def vaccination_view(
    entry: Vaccination, names: Mapping[str, str] | None = None
) -> VaccinationView:
    """
    Convert a stored vaccination into its view.

    input arguments:
    - entry: stored vaccination with vaccinating person
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - measure_label
    output arguments:
    View of the vaccination (VaccinationView)
    """
    if entry.vaccinated_by is not None:
        responsible = entry.vaccinated_by.display_name
    else:
        responsible = f"extern: {entry.external_source}"
    return VaccinationView(
        id=entry.id,
        measure_code=entry.measure_code,
        measure_name=measure_label(entry.measure_code, names),
        performed_on=entry.performed_on,
        vaccine=entry.vaccine,
        batch_number=entry.batch_number,
        vaccinated_by_id=entry.vaccinated_by_id,
        external_source=entry.external_source,
        responsible=responsible,
        version=entry.version,
    )


def exam_view(
    entry: PreventiveExam, names: Mapping[str, str] | None = None
) -> ExamView:
    """
    Convert a stored examination into its view.

    input arguments:
    - entry: stored examination
    - names: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - measure_label
    output arguments:
    View of the examination (ExamView)
    """
    return ExamView(
        id=entry.id,
        measure_code=entry.measure_code,
        measure_name=measure_label(entry.measure_code, names),
        performed_on=entry.performed_on,
        result=entry.result,
        version=entry.version,
    )


def _newest_first(views: list) -> list:
    """
    Order measures by day, the latest first.

    input arguments:
    - views: views of vaccinations or examinations
    dependencies:
    - none
    output arguments:
    Ordered views (list)
    """
    return sorted(
        views, key=lambda view: (view.performed_on, view.id), reverse=True
    )


class MeasureService(RecordServiceBase):
    """Use cases of the registers of vaccinations and examinations."""

    def vaccinations(self, user_id: int, patient_id: int) -> MeasureRegister:
        """
        Open the register of vaccinations (US-10, US-31).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, vaccination_view, _refusal_views,
          rule_measure_names
        output arguments:
        Register with all vaccinations and refused vaccinations, newest
        first; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.VIEWED_VACCINATIONS,
            )
            names = rule_measure_names(uow.session)
            return MeasureRegister(
                header=self._header(patient),
                current=_newest_first(
                    [
                        vaccination_view(entry, names)
                        for entry in patient.vaccinations
                    ]
                ),
                earlier=[],
                refusals=_refusal_views(
                    patient.refusals,
                    patient.vaccinations,
                    True,
                    self.today(),
                    names,
                ),
            )

    def exams(self, user_id: int, patient_id: int) -> MeasureRegister:
        """
        Open the register of examinations (US-11, US-31).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, exam_view, _refusal_views, rule_measure_names
        output arguments:
        Register with all examinations and refused examinations, newest
        first; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_EXAMS
            )
            names = rule_measure_names(uow.session)
            return MeasureRegister(
                header=self._header(patient),
                current=_newest_first(
                    [exam_view(entry, names) for entry in patient.exams]
                ),
                earlier=[],
                refusals=_refusal_views(
                    patient.refusals,
                    patient.exams,
                    False,
                    self.today(),
                    names,
                ),
            )

    def code_suggestions(self, vaccination: bool) -> list[tuple[str, str]]:
        """
        List the measure codes offered in the forms (Ä-09, Ä-27).

        input arguments:
        - vaccination: True for vaccinations, False for examinations
        dependencies:
        - rule_measure_names, suggestions
        output arguments:
        Standard measures and codes of active recall rules with their
        names (list of pairs)
        """
        with self._database.unit_of_work() as uow:
            names = rule_measure_names(uow.session, active_only=True)
        return suggestions(vaccination, names)

    def responsible_doctors(self) -> list[tuple[int, str]]:
        """
        List the doctors who may be responsible for a vaccination.

        Medical assistants may give a vaccination on medical order; the
        responsibility and the confirmation stay with a doctor
        (§ 22 IfSG, AE-24).

        input arguments:
        - none
        dependencies:
        - _doctors
        output arguments:
        Pairs of primary key and name of active doctors, ordered by
        name (list)
        """
        with self._database.unit_of_work() as uow:
            return self._doctors(uow.session)

    @staticmethod
    def _doctors(session) -> list[tuple[int, str]]:
        """
        Query the active doctors.

        input arguments:
        - session: session of the running unit of work
        dependencies:
        - none
        output arguments:
        Pairs of primary key and name (list)
        """
        rows = session.execute(
            select(UserAccount.id, UserAccount.display_name)
            .where(
                UserAccount.active.is_(True),
                UserAccount.role == Role.DOCTOR,
            )
            .order_by(UserAccount.display_name)
        )
        return [(row.id, row.display_name) for row in rows]

    def vaccination(self, patient_id: int, entry_id: int) -> VaccinationView:
        """
        Load one vaccination for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the vaccination
        dependencies:
        - _entry, rule_measure_names
        output arguments:
        View of the vaccination; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return vaccination_view(
                self._entry(uow.session, Vaccination, patient_id, entry_id),
                rule_measure_names(uow.session),
            )

    def exam(self, patient_id: int, entry_id: int) -> ExamView:
        """
        Load one examination for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the examination
        dependencies:
        - _entry, rule_measure_names
        output arguments:
        View of the examination; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return exam_view(
                self._entry(uow.session, PreventiveExam, patient_id, entry_id),
                rule_measure_names(uow.session),
            )

    def _checked_vaccination(self, session, entered, keep_id=None):
        """
        Check a vaccination against the responsible doctors (AE-24).

        input arguments:
        - session: session of the running unit of work
        - entered: form values of the vaccination
        - keep_id: responsible doctor of the stored vaccination, who stays
          valid if the account is no longer active, or None
        dependencies:
        - check_vaccination, _doctors
        output arguments:
        Checked data; raises ValidationError
        """
        doctors = {key for key, _ in self._doctors(session)}
        if keep_id is not None:
            kept = session.get(UserAccount, keep_id)
            if kept is not None and kept.role is Role.DOCTOR:
                doctors.add(keep_id)
        data, errors = check_vaccination(entered, self.today(), doctors)
        if errors:
            raise ValidationError(errors)
        return data

    def create_vaccination(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Document a vaccination (US-10, GR-12, GR-32).

        input arguments:
        - user_id: person documenting the vaccination
        - patient_id: primary key of the patient
        - entered: form values of the vaccination
        dependencies:
        - _checked_vaccination, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            data = self._checked_vaccination(uow.session, entered)
            entry = Vaccination(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_VACCINATION, entry, None)

    def update_vaccination(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a vaccination (GR-07, GR-08).

        input arguments:
        - user_id: person correcting the vaccination
        - patient_id: primary key of the patient
        - entry_id: primary key of the vaccination
        - expected_version: version the form was opened with
        - entered: form values of the vaccination
        dependencies:
        - ensure_version, _checked_vaccination, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Vaccination, patient_id, entry_id)
            ensure_version(entry, expected_version)
            data = self._checked_vaccination(
                uow.session, entered, entry.vaccinated_by_id
            )
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_VACCINATION, entry, before
                )

    def create_exam(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Document a preventive or follow-up examination (US-11, GR-12).

        input arguments:
        - user_id: doctor documenting the examination
        - patient_id: primary key of the patient
        - entered: form values of the examination
        dependencies:
        - check_exam, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        data, errors = check_exam(entered, self.today())
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            if errors:
                raise ValidationError(errors)
            entry = PreventiveExam(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_EXAM, entry, None)

    def update_exam(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct an examination (GR-07, GR-08).

        input arguments:
        - user_id: doctor correcting the examination
        - patient_id: primary key of the patient
        - entry_id: primary key of the examination
        - expected_version: version the form was opened with
        - entered: form values of the examination
        dependencies:
        - ensure_version, check_exam, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        data, errors = check_exam(entered, self.today())
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(
                uow.session, PreventiveExam, patient_id, entry_id
            )
            ensure_version(entry, expected_version)
            if errors:
                raise ValidationError(errors)
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(uow.session, user_id, ENTITY_EXAM, entry, before)

    # ----- refusals (US-31) ----------------------------------------------

    @staticmethod
    def _declinable_hint(session, patient_id: int, hint_id: int):
        """
        Load an open due or overdue hint of a record (US-31).

        input arguments:
        - session: session of the running unit of work
        - patient_id: primary key of the patient
        - hint_id: primary key of the hint
        dependencies:
        - none
        output arguments:
        The stored hint; raises NotFoundError if it does not belong to
        the record, ConflictError if it is not open, due or overdue
        """
        hint = session.get(RecallHint, hint_id)
        if hint is None or hint.patient_id != patient_id:
            raise NotFoundError()
        if hint.status is not HintStatus.OPEN or hint.kind not in (
            HintKind.DUE,
            HintKind.OVERDUE,
        ):
            raise ConflictError(MSG_HINT_NOT_OPEN)
        return hint

    def refusal_source(self, patient_id: int, hint_id: int) -> RefusalSource:
        """
        Load the hint a refusal is documented for (D04, US-31).

        input arguments:
        - patient_id: primary key of the patient
        - hint_id: primary key of the hint
        dependencies:
        - _declinable_hint, default_follow_up, rule_measure_names
        output arguments:
        The hint with the preset follow-up; raises NotFoundError or
        ConflictError
        """
        with self._database.unit_of_work() as uow:
            hint = self._declinable_hint(uow.session, patient_id, hint_id)
            rule = hint.rule
            return RefusalSource(
                hint_id=hint.id,
                rule_key=rule.key,
                rule_name=rule.name,
                measure_code=rule.measure_code,
                measure_name=measure_label(
                    rule.measure_code, rule_measure_names(uow.session)
                ),
                kind=hint.kind,
                due_on=hint.due_on,
                follow_up_on=default_follow_up(
                    self.today(), rule.interval_months
                ),
            )

    def create_refusal(
        self,
        user_id: int,
        patient_id: int,
        hint_id: int,
        entered: dict[str, str],
    ) -> None:
        """
        Document the refusal of a due measure (US-31, GR-35, GR-36).

        The documenting doctor is the one who informed the person. The
        recall check afterwards lets the hint rest (GR-35).

        input arguments:
        - user_id: doctor documenting the refusal
        - patient_id: primary key of the patient
        - hint_id: primary key of the due or overdue hint
        - entered: form values refused_on, follow_up_on and explanation
        dependencies:
        - _declinable_hint, check_refusal, _record
        output arguments:
        none; raises NotFoundError, ConflictError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            hint = self._declinable_hint(uow.session, patient_id, hint_id)
            data, errors = check_refusal(entered, self.today())
            if errors:
                raise ValidationError(errors)
            entry = MeasureRefusal(
                patient_id=patient_id,
                measure_code=hint.rule.measure_code,
                informed_by_id=user_id,
                **vars(data),
            )
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_REFUSAL, entry, None)

    def refusal(self, patient_id: int, entry_id: int) -> RefusalView:
        """
        Load one refusal for the edit form (US-31).

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the refusal
        dependencies:
        - _entry, refusal_view, rule_measure_names
        output arguments:
        View of the refusal; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            entry = self._entry(
                uow.session, MeasureRefusal, patient_id, entry_id
            )
            patient = self._patient(uow.session, patient_id)
            performed = [
                measure.performed_on
                for measure in (*patient.vaccinations, *patient.exams)
                if measure.measure_code == entry.measure_code
            ]
            return refusal_view(
                entry,
                self.today(),
                max(performed, default=None),
                rule_measure_names(uow.session),
            )

    def update_refusal(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a refusal or document its withdrawal (GR-07, GR-08).

        input arguments:
        - user_id: doctor correcting the refusal
        - patient_id: primary key of the patient
        - entry_id: primary key of the refusal
        - expected_version: version the form was opened with
        - entered: form values refused_on, follow_up_on, explanation and
          withdrawn_on
        dependencies:
        - ensure_version, check_refusal, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        data, errors = check_refusal(entered, self.today(), withdrawal=True)
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(
                uow.session, MeasureRefusal, patient_id, entry_id
            )
            ensure_version(entry, expected_version)
            if errors:
                raise ValidationError(errors)
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_REFUSAL, entry, before
                )
