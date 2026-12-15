"""
Medical record: overview, diagnoses, allergies and medication.

Implements US-05 to US-08 with the dialogs D04 and D05. Every opening of
a register is written to the access protocol (NFA-03), every creation
and change to the change history (GR-07). Entries are never deleted
(GR-06); changes need the version the form was opened with (GR-08).
Doctors and medical assistants print the current medication as medication
plan for the person (US-26); the plan is not stored, its creation is
protocolled.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConflictError,
    ValidationError,
)
from praxisrecall.domain.medication_plan import PlanSchedule, plan_schedule
from praxisrecall.domain.record import (
    MSG_CLOSED_BEFORE,
    MSG_LIFTED_BEFORE,
    NONE_KNOWN,
    DiagnosisKind,
    check_allergy,
    check_diagnosis,
    check_end_date,
    check_medication,
    is_current_medication,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    Allergy,
    Diagnosis,
    Medication,
    Patient,
    UserAccount,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.family_history_service import (
    FamilyHistory,
    family_history,
)
from praxisrecall.services.recall_check import HintView, hint_views, run_check
from praxisrecall.services.record_base import (
    RecordHeader,
    RecordServiceBase,
    Register,
    allergy_view,
    snapshot,
)
from praxisrecall.services.risk_factor_service import (
    RiskSummary,
    risk_summaries,
)
from praxisrecall.services.vitals_service import (
    LatestVitals,
    latest_vitals,
    vital_views,
)

#: Kinds of entries in the change history.
ENTITY_DIAGNOSIS = "diagnosis"
ENTITY_ALLERGY = "allergy"
ENTITY_MEDICATION = "medication"
_MSG_CLOSED = "Die Diagnose ist bereits abgeschlossen."
_MSG_LIFTED = "Der Eintrag ist bereits aufgehoben."
_MSG_DISCONTINUED = "Die Medikation ist bereits abgesetzt."
_MSG_ALLERGY_EXISTS = (
    "„keine bekannt“ ist nur wählbar, wenn keine Allergie erfasst ist."
)
_MSG_NONE_KNOWN_EXISTS = "„keine bekannt“ ist bereits dokumentiert."


@dataclass(frozen=True)
class DiagnosisView:
    """
    Diagnosis as shown in the record.

    attributes:
    - id, icd10_code, designation, kind, diagnosed_on, closed_on:
      stored values
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    icd10_code: str
    designation: str
    kind: DiagnosisKind
    diagnosed_on: date
    closed_on: date | None
    version: int


@dataclass(frozen=True)
class MedicationView:
    """
    Medication as shown in the record.

    attributes:
    - id, substance, dosage, schedule, start_date, end_date,
      prescribed_by_id, external_source: stored values
    - prescriber: name of the prescribing doctor or the external place
    - current: True if the medication belongs to the current medication
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    substance: str
    dosage: str
    schedule: str
    start_date: date
    end_date: date | None
    prescribed_by_id: int | None
    external_source: str | None
    prescriber: str
    current: bool
    version: int


@dataclass(frozen=True)
class PlanEntry:
    """
    Medication as listed in the medication plan (US-26).

    attributes:
    - substance, dosage, start_date: stored values
    - schedule: schedule spread over the times of day (GR-37)
    - prescriber: prescribing doctor or place outside the practice
    """

    substance: str
    dosage: str
    schedule: PlanSchedule
    start_date: date
    prescriber: str


@dataclass(frozen=True)
class MedicationPlan:
    """
    Medication plan of a person to take home (US-26).

    attributes:
    - header: person and allergies (GR-13)
    - regular: current medication taken at fixed times
    - as_needed: current medication taken as needed
    - printed_on: day of printing
    - printed_by: doctor or medical assistant who prints the plan
    """

    header: RecordHeader
    regular: list[PlanEntry]
    as_needed: list[PlanEntry]
    printed_on: date
    printed_by: str


@dataclass(frozen=True)
class RecordOverview:
    """
    Overview register of the record (US-05).

    attributes:
    - header: record header
    - hints: due measures of the person, sorted by due date
    - open_diagnoses: diagnoses that are not closed
    - current_medications: current medication
    - closed_count: number of closed diagnoses
    - discontinued_count: number of discontinued medications
    - vitals: latest value of every vital sign (Ä-15)
    - risks: current state of smoking and alcohol (US-24)
    - family: family history, first degree first (US-25)
    """

    header: RecordHeader
    hints: list[HintView]
    open_diagnoses: list[DiagnosisView]
    closed_count: int
    current_medications: list[MedicationView]
    discontinued_count: int
    vitals: LatestVitals
    risks: list[RiskSummary]
    family: FamilyHistory


def _diagnosis_view(entry: Diagnosis) -> DiagnosisView:
    """
    Convert a stored diagnosis into its view.

    input arguments:
    - entry: stored diagnosis
    dependencies:
    - none
    output arguments:
    View of the diagnosis (DiagnosisView)
    """
    return DiagnosisView(
        id=entry.id,
        icd10_code=entry.icd10_code,
        designation=entry.designation,
        kind=entry.kind,
        diagnosed_on=entry.diagnosed_on,
        closed_on=entry.closed_on,
        version=entry.version,
    )


def _medication_view(entry: Medication, today: date) -> MedicationView:
    """
    Convert a stored medication into its view.

    input arguments:
    - entry: stored medication with prescribing doctor
    - today: current day
    dependencies:
    - is_current_medication
    output arguments:
    View of the medication (MedicationView)
    """
    if entry.prescribed_by is not None:
        prescriber = entry.prescribed_by.display_name
    else:
        prescriber = f"extern: {entry.external_source}"
    return MedicationView(
        id=entry.id,
        substance=entry.substance,
        dosage=entry.dosage,
        schedule=entry.schedule,
        start_date=entry.start_date,
        end_date=entry.end_date,
        prescribed_by_id=entry.prescribed_by_id,
        external_source=entry.external_source,
        prescriber=prescriber,
        current=is_current_medication(entry.end_date, today),
        version=entry.version,
    )


class RecordService(RecordServiceBase):
    """Use cases of overview, diagnoses, allergies and medication."""

    # ----- reading ------------------------------------------------------

    def overview(self, user_id: int, patient_id: int) -> RecordOverview:
        """
        Open the overview of a record (US-05).

        Opening a record starts the recall check for the person, so the
        overview begins with the current due measures (specification
        3.1, D04).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, run_check, hint_views, risk_summaries,
          family_history
        output arguments:
        Overview register; raises NotFoundError
        """
        today = self.today()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_OVERVIEW
            )
            run_check(uow.session, today, self._clock(), [patient.id])
            medications = [
                _medication_view(entry, today) for entry in patient.medications
            ]
            return RecordOverview(
                header=self._header(patient),
                hints=hint_views(uow.session, today, patient.id),
                open_diagnoses=[
                    _diagnosis_view(entry)
                    for entry in patient.diagnoses
                    if entry.closed_on is None
                ],
                closed_count=sum(
                    entry.closed_on is not None for entry in patient.diagnoses
                ),
                current_medications=[m for m in medications if m.current],
                discontinued_count=sum(not m.current for m in medications),
                vitals=latest_vitals(vital_views(patient)),
                risks=risk_summaries(patient, today),
                family=family_history(patient),
            )

    def diagnoses(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of diagnoses (US-06).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header
        output arguments:
        Register with open and closed diagnoses; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_DIAGNOSES
            )
            views = [_diagnosis_view(entry) for entry in patient.diagnoses]
            return Register(
                header=self._header(patient),
                current=[d for d in views if d.closed_on is None],
                earlier=[d for d in views if d.closed_on is not None],
            )

    def allergies(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of allergies (US-07).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header
        output arguments:
        Register with active and lifted entries; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_ALLERGIES
            )
            views = [allergy_view(entry) for entry in patient.allergies]
            return Register(
                header=self._header(patient),
                current=[a for a in views if a.lifted_on is None],
                earlier=[a for a in views if a.lifted_on is not None],
            )

    def medications(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of medications (US-08).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header
        output arguments:
        Register with current and discontinued medications; raises
        NotFoundError
        """
        today = self.today()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.VIEWED_MEDICATION,
            )
            views = [
                _medication_view(entry, today) for entry in patient.medications
            ]
            return Register(
                header=self._header(patient),
                current=[m for m in views if m.current],
                earlier=[m for m in views if not m.current],
            )

    def medication_plan(self, user_id: int, patient_id: int) -> MedicationPlan:
        """
        Compile the medication plan of a person (US-26, GR-37).

        The plan lists the current medication by substance, medication
        taken as needed in a section of its own. It is not stored; its
        creation is written to the access protocol (NFA-03).

        input arguments:
        - user_id: doctor or medical assistant printing the plan
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, is_current_medication, plan_schedule
        output arguments:
        Medication plan; raises NotFoundError
        """
        today = self.today()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.MEDICATION_PLAN_CREATED,
            )
            author = uow.session.get(UserAccount, user_id)
            entries = [
                PlanEntry(
                    substance=entry.substance,
                    dosage=entry.dosage,
                    schedule=plan_schedule(entry.schedule),
                    start_date=entry.start_date,
                    prescriber=entry.prescribed_by.display_name
                    if entry.prescribed_by is not None
                    else entry.external_source or "",
                )
                for entry in sorted(
                    patient.medications,
                    key=lambda item: (item.substance.casefold(), item.id),
                )
                if is_current_medication(entry.end_date, today)
            ]
            return MedicationPlan(
                header=self._header(patient),
                regular=[e for e in entries if not e.schedule.as_needed],
                as_needed=[e for e in entries if e.schedule.as_needed],
                printed_on=today,
                printed_by=author.display_name,
            )

    def doctors(self) -> list[tuple[int, str]]:
        """
        List the active doctors who may prescribe (GR-32).

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        Pairs of primary key and name, ordered by name (list)
        """
        with self._database.unit_of_work() as uow:
            accounts = uow.session.scalars(
                select(UserAccount)
                .where(
                    UserAccount.role == Role.DOCTOR,
                    UserAccount.active.is_(True),
                )
                .order_by(UserAccount.display_name)
            )
            return [(account.id, account.display_name) for account in accounts]

    def diagnosis(self, patient_id: int, entry_id: int) -> DiagnosisView:
        """
        Load one diagnosis for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the diagnosis
        dependencies:
        - _entry
        output arguments:
        View of the diagnosis; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return _diagnosis_view(
                self._entry(uow.session, Diagnosis, patient_id, entry_id)
            )

    def medication(self, patient_id: int, entry_id: int) -> MedicationView:
        """
        Load one medication for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the medication
        dependencies:
        - _entry
        output arguments:
        View of the medication; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            return _medication_view(
                self._entry(uow.session, Medication, patient_id, entry_id),
                self.today(),
            )

    # ----- writing ------------------------------------------------------

    def create_diagnosis(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Document a diagnosis (US-06).

        input arguments:
        - user_id: doctor documenting the diagnosis
        - patient_id: primary key of the patient
        - entered: form values icd10_code, designation, kind,
          diagnosed_on
        dependencies:
        - check_diagnosis, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        data, errors = check_diagnosis(
            entered.get("icd10_code", ""),
            entered.get("designation", ""),
            entered.get("kind", ""),
            entered.get("diagnosed_on", ""),
            self.today(),
        )
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            if errors:
                raise ValidationError(errors)
            entry = Diagnosis(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_DIAGNOSIS, entry, None)

    def update_diagnosis(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a diagnosis (GR-07, GR-08).

        input arguments:
        - user_id: doctor changing the diagnosis
        - patient_id: primary key of the patient
        - entry_id: primary key of the diagnosis
        - expected_version: version the form was opened with
        - entered: form values as for create_diagnosis
        dependencies:
        - ensure_version, check_diagnosis, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        data, errors = check_diagnosis(
            entered.get("icd10_code", ""),
            entered.get("designation", ""),
            entered.get("kind", ""),
            entered.get("diagnosed_on", ""),
            self.today(),
        )
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Diagnosis, patient_id, entry_id)
            ensure_version(entry, expected_version)
            if (
                not errors
                and entry.closed_on
                and data.diagnosed_on > (entry.closed_on)
            ):
                errors["diagnosed_on"] = MSG_CLOSED_BEFORE
            if errors:
                raise ValidationError(errors)
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_DIAGNOSIS, entry, before
                )

    def close_diagnosis(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        date_text: str,
    ) -> None:
        """
        Mark a diagnosis as closed instead of deleting it (US-06, GR-09).

        input arguments:
        - user_id: doctor closing the diagnosis
        - patient_id: primary key of the patient
        - entry_id: primary key of the diagnosis
        - expected_version: version the register was opened with
        - date_text: day of the closure as entered
        dependencies:
        - ensure_version, check_end_date, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError,
        ConflictError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Diagnosis, patient_id, entry_id)
            ensure_version(entry, expected_version)
            if entry.closed_on is not None:
                raise ConflictError(_MSG_CLOSED)
            day, problem = check_end_date(
                date_text, self.today(), entry.diagnosed_on, MSG_CLOSED_BEFORE
            )
            if problem:
                raise ValidationError({f"entry_{entry_id}": problem})
            before = snapshot(entry)
            entry.closed_on = day
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_DIAGNOSIS, entry, before)

    def _lift_none_known(self, session, patient: Patient, user_id: int):
        """
        Lift the entry "keine bekannt" when an allergy is recorded (GR-34).

        input arguments:
        - session: session of the running writing unit of work
        - patient: stored patient with allergies
        - user_id: person recording the allergy
        dependencies:
        - _record
        output arguments:
        none
        """
        for entry in patient.allergies:
            if entry.trigger == NONE_KNOWN and entry.lifted_on is None:
                before = snapshot(entry)
                entry.lifted_on = self.today()
                session.flush()
                self._record(session, user_id, ENTITY_ALLERGY, entry, before)

    def create_allergy(
        self, user_id: int, patient_id: int, trigger: str, reaction: str
    ) -> None:
        """
        Record an allergy or intolerance (US-07, GR-34).

        input arguments:
        - user_id: doctor recording the allergy
        - patient_id: primary key of the patient
        - trigger: trigger as entered
        - reaction: reaction as entered (optional)
        dependencies:
        - check_allergy, _lift_none_known, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        data, errors = check_allergy(trigger, reaction)
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            if errors:
                raise ValidationError(errors)
            self._lift_none_known(uow.session, patient, user_id)
            entry = Allergy(
                patient_id=patient_id,
                trigger=data.trigger,
                reaction=data.reaction,
                recorded_on=self.today(),
            )
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_ALLERGY, entry, None)

    def record_no_known_allergies(self, user_id: int, patient_id: int) -> None:
        """
        Document explicitly that no allergies are known (US-07, GR-34).

        input arguments:
        - user_id: doctor documenting the statement
        - patient_id: primary key of the patient
        dependencies:
        - _record
        output arguments:
        none; raises NotFoundError or ConflictError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            active = [a for a in patient.allergies if a.lifted_on is None]
            if any(a.trigger == NONE_KNOWN for a in active):
                raise ConflictError(_MSG_NONE_KNOWN_EXISTS)
            if active:
                raise ConflictError(_MSG_ALLERGY_EXISTS)
            entry = Allergy(
                patient_id=patient_id,
                trigger=NONE_KNOWN,
                reaction=None,
                recorded_on=self.today(),
            )
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_ALLERGY, entry, None)

    def lift_allergy(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        date_text: str,
    ) -> None:
        """
        Lift an allergy entry with a date instead of deleting it (GR-34).

        input arguments:
        - user_id: doctor lifting the entry
        - patient_id: primary key of the patient
        - entry_id: primary key of the allergy
        - expected_version: version the register was opened with
        - date_text: day of the lifting as entered
        dependencies:
        - ensure_version, check_end_date, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError,
        ConflictError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Allergy, patient_id, entry_id)
            ensure_version(entry, expected_version)
            if entry.lifted_on is not None:
                raise ConflictError(_MSG_LIFTED)
            day, problem = check_end_date(
                date_text, self.today(), entry.recorded_on, MSG_LIFTED_BEFORE
            )
            if problem:
                raise ValidationError({f"entry_{entry_id}": problem})
            before = snapshot(entry)
            entry.lifted_on = day
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_ALLERGY, entry, before)

    def _doctor_ids(self, session) -> set[int]:
        """
        Return the active doctors who may prescribe (GR-32).

        input arguments:
        - session: session of the running unit of work
        dependencies:
        - none
        output arguments:
        Primary keys of active doctor accounts (set)
        """
        return set(
            session.scalars(
                select(UserAccount.id).where(
                    UserAccount.role == Role.DOCTOR,
                    UserAccount.active.is_(True),
                )
            )
        )

    def create_medication(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Record a medication (US-08, GR-10, GR-32).

        input arguments:
        - user_id: doctor recording the medication
        - patient_id: primary key of the patient
        - entered: form values of the medication
        dependencies:
        - check_medication, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            data, errors = check_medication(
                entered, self.today(), self._doctor_ids(uow.session)
            )
            if errors:
                raise ValidationError(errors)
            entry = Medication(patient_id=patient_id, **vars(data))
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_MEDICATION, entry, None)

    def update_medication(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a medication (GR-07, GR-08, GR-10).

        input arguments:
        - user_id: doctor changing the medication
        - patient_id: primary key of the patient
        - entry_id: primary key of the medication
        - expected_version: version the form was opened with
        - entered: form values of the medication
        dependencies:
        - ensure_version, check_medication, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Medication, patient_id, entry_id)
            ensure_version(entry, expected_version)
            doctors = self._doctor_ids(uow.session)
            if entry.prescribed_by_id is not None:
                doctors.add(entry.prescribed_by_id)
            data, errors = check_medication(entered, self.today(), doctors)
            if errors:
                raise ValidationError(errors)
            before = snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_MEDICATION, entry, before
                )

    def discontinue_medication(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
    ) -> None:
        """
        Discontinue a medication: the end date becomes today (GR-10).

        input arguments:
        - user_id: doctor discontinuing the medication
        - patient_id: primary key of the patient
        - entry_id: primary key of the medication
        - expected_version: version the register was opened with
        dependencies:
        - ensure_version, is_current_medication, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ConflictError
        """
        today = self.today()
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, Medication, patient_id, entry_id)
            ensure_version(entry, expected_version)
            if not is_current_medication(entry.end_date, today):
                raise ConflictError(_MSG_DISCONTINUED)
            before = snapshot(entry)
            entry.end_date = max(today, entry.start_date)
            uow.session.flush()
            self._record(
                uow.session, user_id, ENTITY_MEDICATION, entry, before
            )
