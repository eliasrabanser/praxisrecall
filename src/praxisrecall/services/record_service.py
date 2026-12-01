"""
Medical record: overview, diagnoses, allergies and medication.

Implements US-05 to US-08 with the dialogs D04 and D05. Every opening of
a register is written to the access protocol (NFA-03), every creation
and change to the change history (GR-07). Entries are never deleted
(GR-06); changes need the version the form was opened with (GR-08).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.errors import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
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
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    Allergy,
    Diagnosis,
    Medication,
    Patient,
    UserAccount,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.history_service import record_change
from praxisrecall.services.patient_service import PatientView, patient_view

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
class AllergyView:
    """
    Allergy entry as shown in the record.

    attributes:
    - id, trigger, reaction, recorded_on, lifted_on: stored values
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    trigger: str
    reaction: str | None
    recorded_on: date
    lifted_on: date | None
    version: int

    @property
    def none_known(self) -> bool:
        """Return True for the entry "keine bekannt"."""
        return self.trigger == NONE_KNOWN


@dataclass(frozen=True)
class AllergyStatus:
    """
    Allergies for the header of every record view (GR-13).

    attributes:
    - active: allergies that are not lifted
    - none_known: True if "keine bekannt" is documented and not lifted
    """

    active: list[AllergyView]
    none_known: bool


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
class RecordHeader:
    """
    Header shown above every register of the record (D04).

    attributes:
    - patient: master data of the patient
    - allergies: allergies for the header (GR-13)
    """

    patient: PatientView
    allergies: AllergyStatus


@dataclass(frozen=True)
class RecordOverview:
    """
    Overview register of the record (US-05).

    attributes:
    - header: record header
    - open_diagnoses: diagnoses that are not closed
    - current_medications: current medication
    - discontinued_count: number of medications in the history
    """

    header: RecordHeader
    open_diagnoses: list[DiagnosisView]
    current_medications: list[MedicationView]
    discontinued_count: int


@dataclass(frozen=True)
class Register:
    """
    Register of one kind of entry, split into current and earlier ones.

    attributes:
    - header: record header
    - current: open, active or current entries
    - earlier: closed, lifted or discontinued entries
    """

    header: RecordHeader
    current: list
    earlier: list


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


def _allergy_view(entry: Allergy) -> AllergyView:
    """
    Convert a stored allergy into its view.

    input arguments:
    - entry: stored allergy
    dependencies:
    - none
    output arguments:
    View of the allergy (AllergyView)
    """
    return AllergyView(
        id=entry.id,
        trigger=entry.trigger,
        reaction=entry.reaction,
        recorded_on=entry.recorded_on,
        lifted_on=entry.lifted_on,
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


def _snapshot(entry) -> dict:
    """
    Describe an entry of the record for the change history.

    input arguments:
    - entry: stored diagnosis, allergy or medication
    dependencies:
    - none
    output arguments:
    Content of the entry with dates in ISO format (dict)
    """
    content = {}
    for column in entry.__table__.columns:
        if column.name in ("id", "version"):
            continue
        value = getattr(entry, column.name)
        if isinstance(value, date):
            value = value.isoformat()
        elif hasattr(value, "value"):
            value = value.value
        content[column.name] = value
    return content


class RecordService:
    """Use cases of the record registers and their entries."""

    def __init__(
        self, database: Database, clock: Callable[[], datetime] = utc_now
    ) -> None:
        """
        Create the service.

        input arguments:
        - database: practice database
        - clock: function that returns the current time in UTC
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database
        self._clock = clock

    def today(self) -> date:
        """
        Return the current day in local time.

        input arguments:
        - none
        dependencies:
        - to_local
        output arguments:
        Current local day (date)
        """
        return to_local(self._clock()).date()

    # ----- reading ------------------------------------------------------

    def _open(self, session, user_id: int, patient_id: int) -> Patient:
        """
        Load a record and write the access to the protocol (NFA-03).

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - add_access_entry
        output arguments:
        The stored patient; raises NotFoundError
        """
        patient = session.get(Patient, patient_id)
        if patient is None:
            raise NotFoundError()
        add_access_entry(
            session,
            user_id,
            AccessAction.PATIENT_VIEWED,
            self._clock(),
            patient_id=patient.id,
        )
        return patient

    def _header(self, patient: Patient) -> RecordHeader:
        """
        Build the header of the record with the allergies (GR-13).

        input arguments:
        - patient: stored patient with allergies
        dependencies:
        - patient_view, _allergy_view
        output arguments:
        Record header (RecordHeader)
        """
        active = [
            _allergy_view(entry)
            for entry in patient.allergies
            if entry.lifted_on is None
        ]
        return RecordHeader(
            patient=patient_view(patient, self.today()),
            allergies=AllergyStatus(
                active=[entry for entry in active if not entry.none_known],
                none_known=any(entry.none_known for entry in active),
            ),
        )

    def header(self, user_id: int, patient_id: int) -> RecordHeader:
        """
        Open a record and return its header (forms of dialog D05).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header
        output arguments:
        Record header; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            return self._header(self._open(uow.session, user_id, patient_id))

    def overview(self, user_id: int, patient_id: int) -> RecordOverview:
        """
        Open the overview of a record (US-05).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header
        output arguments:
        Overview register; raises NotFoundError
        """
        today = self.today()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(uow.session, user_id, patient_id)
            medications = [
                _medication_view(entry, today) for entry in patient.medications
            ]
            return RecordOverview(
                header=self._header(patient),
                open_diagnoses=[
                    _diagnosis_view(entry)
                    for entry in patient.diagnoses
                    if entry.closed_on is None
                ],
                current_medications=[m for m in medications if m.current],
                discontinued_count=sum(not m.current for m in medications),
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
            patient = self._open(uow.session, user_id, patient_id)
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
            patient = self._open(uow.session, user_id, patient_id)
            views = [_allergy_view(entry) for entry in patient.allergies]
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
            patient = self._open(uow.session, user_id, patient_id)
            views = [
                _medication_view(entry, today) for entry in patient.medications
            ]
            return Register(
                header=self._header(patient),
                current=[m for m in views if m.current],
                earlier=[m for m in views if not m.current],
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

    @staticmethod
    def _entry(session, model, patient_id: int, entry_id: int):
        """
        Load an entry of a record and check that it belongs to it.

        input arguments:
        - session: session of the running unit of work
        - model: class of the entry
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        dependencies:
        - none
        output arguments:
        The stored entry; raises NotFoundError
        """
        entry = session.get(model, entry_id)
        if entry is None or entry.patient_id != patient_id:
            raise NotFoundError()
        return entry

    def _patient(self, session, patient_id: int) -> Patient:
        """
        Load the patient of a change.

        input arguments:
        - session: session of the running unit of work
        - patient_id: primary key of the patient
        dependencies:
        - none
        output arguments:
        The stored patient; raises NotFoundError
        """
        patient = session.get(Patient, patient_id)
        if patient is None:
            raise NotFoundError()
        return patient

    def _record(self, session, user_id, entity, entry, before) -> None:
        """
        Write change history and access protocol for a change.

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person making the change
        - entity: kind of entry in the change history
        - entry: created or changed entry (already flushed)
        - before: content before the change, or None at creation
        dependencies:
        - record_change, add_access_entry
        output arguments:
        none
        """
        now = self._clock()
        record_change(
            session, user_id, entity, entry.id, before, _snapshot(entry), now
        )
        add_access_entry(
            session,
            user_id,
            AccessAction.ENTRY_CREATED
            if before is None
            else AccessAction.ENTRY_UPDATED,
            now,
            patient_id=entry.patient_id,
        )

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
            before = _snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if _snapshot(entry) != before:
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
            before = _snapshot(entry)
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
                before = _snapshot(entry)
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
            before = _snapshot(entry)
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
            before = _snapshot(entry)
            for name, value in vars(data).items():
                setattr(entry, name, value)
            if _snapshot(entry) != before:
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
            before = _snapshot(entry)
            entry.end_date = max(today, entry.start_date)
            uow.session.flush()
            self._record(
                uow.session, user_id, ENTITY_MEDICATION, entry, before
            )
