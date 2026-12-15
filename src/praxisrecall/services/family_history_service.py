"""
Family history of the medical record (US-25, D04, D05, Ä-38).

Doctors and medical assistants record diseases of relatives of the
first and second degree (table 7). Entries are lifted with a date
instead of deleted; "keine bekannt" documents that no diseases in the
family are known and is lifted as soon as a disease is recorded
(GR-40, GR-41). The register "Anamnese" and the overview list the
active entries, first degree first.
"""

from dataclasses import dataclass
from datetime import date

from praxisrecall.domain.errors import ConflictError, ValidationError
from praxisrecall.domain.family_history import (
    MSG_ENTRY_EXISTS,
    MSG_NONE_KNOWN_EXISTS,
    FamilyCondition,
    Relative,
    check_family_history,
    condition_text,
    entry_order,
)
from praxisrecall.domain.record import MSG_LIFTED_BEFORE, check_end_date
from praxisrecall.persistence.models import FamilyHistoryEntry, Patient
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.record_base import RecordServiceBase, snapshot

#: Kind of entry in the change history.
ENTITY_FAMILY_HISTORY = "family_history"
MSG_LIFTED = "Der Eintrag ist bereits aufgehoben."
MSG_NOT_EDITABLE = "„keine bekannt“ lässt sich nicht bearbeiten, nur aufheben."


@dataclass(frozen=True)
class FamilyView:
    """
    Entry of the family history as shown in the record.

    attributes:
    - id, relative, condition, designation, onset_age, recorded_on,
      lifted_on: stored values
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    relative: Relative | None
    condition: FamilyCondition
    designation: str | None
    onset_age: int | None
    recorded_on: date
    lifted_on: date | None
    version: int

    @property
    def none_known(self) -> bool:
        """Return True for the entry "keine bekannt"."""
        return self.condition is FamilyCondition.NONE_KNOWN

    @property
    def disease(self) -> str:
        """Return the disease, e.g. "Diabetes mellitus (Typ 2)"."""
        return condition_text(self.condition, self.designation)


@dataclass(frozen=True)
class FamilyHistory:
    """
    Family history of a record (US-25).

    attributes:
    - current: active entries, first degree first (GR-40)
    - earlier: lifted entries in the order they were recorded (GR-41)
    """

    current: list[FamilyView]
    earlier: list[FamilyView]

    @property
    def none_known(self) -> bool:
        """Return True if "keine bekannt" is documented and active."""
        return any(entry.none_known for entry in self.current)

    @property
    def diseases(self) -> list[FamilyView]:
        """Return the active entries with a disease."""
        return [entry for entry in self.current if not entry.none_known]


def family_view(entry: FamilyHistoryEntry) -> FamilyView:
    """
    Convert a stored entry of the family history into its view.

    input arguments:
    - entry: stored entry
    dependencies:
    - none
    output arguments:
    View of the entry (FamilyView)
    """
    return FamilyView(
        id=entry.id,
        relative=entry.relative,
        condition=entry.condition,
        designation=entry.designation,
        onset_age=entry.onset_age,
        recorded_on=entry.recorded_on,
        lifted_on=entry.lifted_on,
        version=entry.version,
    )


def family_history(patient: Patient) -> FamilyHistory:
    """
    Split the family history into active and lifted entries (GR-41).

    input arguments:
    - patient: stored patient with the family history
    dependencies:
    - family_view, entry_order
    output arguments:
    Active entries sorted by degree, relative and disease, and the
    lifted ones (FamilyHistory)
    """
    views = [family_view(entry) for entry in patient.family_history]
    current = sorted(
        (view for view in views if view.lifted_on is None),
        key=lambda view: entry_order(view.relative, view.condition, view.id),
    )
    return FamilyHistory(
        current=current,
        earlier=[view for view in views if view.lifted_on is not None],
    )


class FamilyHistoryService(RecordServiceBase):
    """Use cases of the family history in the register "Anamnese"."""

    def entry(self, patient_id: int, entry_id: int) -> FamilyHistoryEntry:
        """
        Load one entry for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        dependencies:
        - _entry
        output arguments:
        Detached copy of the stored entry; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            entry = self._entry(
                uow.session, FamilyHistoryEntry, patient_id, entry_id
            )
            uow.session.expunge(entry)
            return entry

    @staticmethod
    def _apply(
        patient: Patient, entry: FamilyHistoryEntry, entered: dict[str, str]
    ) -> None:
        """
        Check the form values and copy them into an entry (GR-40).

        input arguments:
        - patient: stored patient with the family history
        - entry: new or stored entry
        - entered: form values relative, condition, designation and
          onset_age
        dependencies:
        - check_family_history
        output arguments:
        none; raises ValidationError
        """
        taken = [
            (other.relative, other.condition, other.designation)
            for other in patient.family_history
            if other.lifted_on is None
            and other.relative is not None
            and other.id != entry.id
        ]
        data, errors = check_family_history(
            entered.get("relative", ""),
            entered.get("condition", ""),
            entered.get("designation", ""),
            entered.get("onset_age", ""),
            taken,
        )
        if errors:
            raise ValidationError(errors)
        entry.relative = data.relative
        entry.condition = data.condition
        entry.designation = data.designation
        entry.onset_age = data.onset_age

    def _lift_none_known(self, session, patient: Patient, user_id: int):
        """
        Lift the entry "keine bekannt" when a disease is recorded (GR-41).

        input arguments:
        - session: session of the running writing unit of work
        - patient: stored patient with the family history
        - user_id: person recording the disease
        dependencies:
        - _record
        output arguments:
        none
        """
        for entry in patient.family_history:
            if (
                entry.condition is FamilyCondition.NONE_KNOWN
                and entry.lifted_on is None
            ):
                before = snapshot(entry)
                entry.lifted_on = self.today()
                session.flush()
                self._record(
                    session, user_id, ENTITY_FAMILY_HISTORY, entry, before
                )

    def create(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Record a disease of a relative (US-25, GR-40, GR-41).

        input arguments:
        - user_id: doctor or medical assistant recording the entry
        - patient_id: primary key of the patient
        - entered: form values relative, condition, designation and
          onset_age
        dependencies:
        - _patient, _apply, _lift_none_known, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            entry = FamilyHistoryEntry(
                patient_id=patient_id, recorded_on=self.today()
            )
            self._apply(patient, entry, entered)
            self._lift_none_known(uow.session, patient, user_id)
            uow.session.add(entry)
            uow.session.flush()
            self._record(
                uow.session, user_id, ENTITY_FAMILY_HISTORY, entry, None
            )

    def update(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct an active entry of the family history (GR-07, GR-08).

        input arguments:
        - user_id: doctor or medical assistant correcting the entry
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        - expected_version: version the form was opened with
        - entered: form values relative, condition, designation and
          onset_age
        dependencies:
        - ensure_version, _apply, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError,
        ConflictError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(
                uow.session, FamilyHistoryEntry, patient_id, entry_id
            )
            ensure_version(entry, expected_version)
            if entry.condition is FamilyCondition.NONE_KNOWN:
                raise ConflictError(MSG_NOT_EDITABLE)
            if entry.lifted_on is not None:
                raise ConflictError(MSG_LIFTED)
            before = snapshot(entry)
            patient = self._patient(uow.session, patient_id)
            self._apply(patient, entry, entered)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session,
                    user_id,
                    ENTITY_FAMILY_HISTORY,
                    entry,
                    before,
                )

    def record_none_known(self, user_id: int, patient_id: int) -> None:
        """
        Document that no diseases in the family are known (GR-41).

        input arguments:
        - user_id: doctor or medical assistant documenting it
        - patient_id: primary key of the patient
        dependencies:
        - _patient, _record
        output arguments:
        none; raises NotFoundError or ConflictError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            active = [
                entry
                for entry in patient.family_history
                if entry.lifted_on is None
            ]
            if any(
                entry.condition is FamilyCondition.NONE_KNOWN
                for entry in active
            ):
                raise ConflictError(MSG_NONE_KNOWN_EXISTS)
            if active:
                raise ConflictError(MSG_ENTRY_EXISTS)
            entry = FamilyHistoryEntry(
                patient_id=patient_id,
                relative=None,
                condition=FamilyCondition.NONE_KNOWN,
                recorded_on=self.today(),
            )
            uow.session.add(entry)
            uow.session.flush()
            self._record(
                uow.session, user_id, ENTITY_FAMILY_HISTORY, entry, None
            )

    def lift(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        date_text: str,
    ) -> None:
        """
        Lift an entry with a date instead of deleting it (GR-41).

        input arguments:
        - user_id: doctor or medical assistant lifting the entry
        - patient_id: primary key of the patient
        - entry_id: primary key of the entry
        - expected_version: version the register was opened with
        - date_text: day of the lifting as entered
        dependencies:
        - ensure_version, check_end_date, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError,
        ConflictError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(
                uow.session, FamilyHistoryEntry, patient_id, entry_id
            )
            ensure_version(entry, expected_version)
            if entry.lifted_on is not None:
                raise ConflictError(MSG_LIFTED)
            day, problem = check_end_date(
                date_text, self.today(), entry.recorded_on, MSG_LIFTED_BEFORE
            )
            if problem:
                raise ValidationError({f"entry_{entry_id}": problem})
            before = snapshot(entry)
            entry.lifted_on = day
            uow.session.flush()
            self._record(
                uow.session, user_id, ENTITY_FAMILY_HISTORY, entry, before
            )
