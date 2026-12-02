"""
Common base of the services for the registers of the medical record.

Opening a register writes the access to the protocol (NFA-03); every
creation and change of an entry is written to the change history
(GR-07) and to the protocol. The header of every register shows the
master data and the allergies (GR-13).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import inspect

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.errors import NotFoundError
from praxisrecall.domain.record import NONE_KNOWN
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import Allergy, Patient
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.history_service import record_change
from praxisrecall.services.patient_service import PatientView, patient_view
from praxisrecall.services.recall_check import run_check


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


def allergy_view(entry: Allergy) -> AllergyView:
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


def snapshot(entry) -> dict:
    """
    Describe an entry of the record for the change history.

    Only the mapped attributes of the entry's own class are read, so
    that subclasses sharing one table (AE-21) are described correctly.

    input arguments:
    - entry: stored entry of the record
    dependencies:
    - none
    output arguments:
    Content of the entry with dates in ISO format (dict)
    """
    content = {}
    for attribute in inspect(entry).mapper.column_attrs:
        if attribute.key in ("id", "version"):
            continue
        value = getattr(entry, attribute.key)
        if isinstance(value, date):
            value = value.isoformat()
        elif hasattr(value, "value"):
            value = value.value
        content[attribute.key] = value
    return content


class RecordServiceBase:
    """Shared use cases of all registers of the medical record."""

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

    def _open(
        self, session, user_id: int, patient_id: int, view: AccessAction
    ) -> Patient:
        """
        Load a record and write the access to the protocol (NFA-03).

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person opening the record
        - patient_id: primary key of the patient
        - view: action naming the opened register (Ä-14)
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
            view,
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
            allergy_view(entry)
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

    def header(
        self, user_id: int, patient_id: int, view: AccessAction
    ) -> RecordHeader:
        """
        Open a record and return its header (forms of dialog D05).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        - view: action naming the register the form belongs to
        dependencies:
        - _open, _header
        output arguments:
        Record header; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(uow.session, user_id, patient_id, view)
            return self._header(patient)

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

        Afterwards the recall check runs again for the person, so that
        a documented vaccination or examination takes effect at once
        (GR-12) and the stored hints stay current.

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person making the change
        - entity: kind of entry in the change history
        - entry: created or changed entry (already flushed)
        - before: content before the change, or None at creation
        dependencies:
        - record_change, add_access_entry, run_check
        output arguments:
        none
        """
        now = self._clock()
        record_change(
            session, user_id, entity, entry.id, before, snapshot(entry), now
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
        run_check(session, self.today(), now, [entry.patient_id])

    def now_local(self) -> datetime:
        """
        Return the current local point in time without time zone.

        input arguments:
        - none
        dependencies:
        - to_local
        output arguments:
        Current local point in time (datetime)
        """
        return to_local(self._clock()).replace(tzinfo=None)
