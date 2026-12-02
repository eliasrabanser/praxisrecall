"""
Patient master data, consents and search (US-02 to US-04, D03, D05, D10).

Every access to a patient record is written to the access protocol
(NFA-03), every creation and change to the change history (GR-07).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import and_, func, or_, select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.patients import (
    MSG_INSURANCE_TAKEN,
    ContactChannel,
    InsuranceType,
    PatientData,
    PatientInput,
    Sex,
    age_on,
    check_consent_date,
    check_patient,
    parse_date,
    search_key,
)
from praxisrecall.persistence.database import NAME_COLLATION, Database
from praxisrecall.persistence.models import Consent, Patient
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.history_service import record_change
from praxisrecall.services.recall_check import run_check

#: Kinds of entries in the change history.
ENTITY_PATIENT = "patient"
ENTITY_CONSENT = "consent"
#: Entries per page of the patient list (D03, Ä-12).
PAGE_SIZE = 50
_MSG_ALREADY_GRANTED = "Für diesen Kanal liegt bereits eine Einwilligung vor."
_MSG_NOT_GRANTED = "Für diesen Kanal liegt keine Einwilligung vor."


@dataclass(frozen=True)
class PatientSummary:
    """
    Hit of the patient search (US-04 AK 2).

    attributes:
    - id: primary key
    - first_name, last_name: names
    - birth_date: date of birth
    - age: age in completed years (GR-03)
    - insurance_number: insurance number
    """

    id: int
    first_name: str
    last_name: str
    birth_date: date
    age: int
    insurance_number: str


@dataclass(frozen=True)
class PatientPage:
    """
    One page of the alphabetical patient list or of the hits (D03).

    attributes:
    - entries: persons on this page, ordered by last and first name
    - page: number of this page, starting with 1
    - pages: number of pages, at least 1
    - total: number of persons in the list
    """

    entries: list[PatientSummary]
    page: int
    pages: int
    total: int

    @property
    def first(self) -> int:
        """Return the position of the first entry on this page."""
        return (self.page - 1) * PAGE_SIZE + 1 if self.total else 0

    @property
    def last(self) -> int:
        """Return the position of the last entry on this page."""
        return min(self.page * PAGE_SIZE, self.total)


@dataclass(frozen=True)
class ConsentView:
    """
    Current state of the consent for one channel (US-03).

    attributes:
    - channel: contact channel
    - granted_on: day of the latest consent, or None
    - revoked_on: day of its revocation, or None
    """

    channel: ContactChannel
    granted_on: date | None
    revoked_on: date | None

    @property
    def active(self) -> bool:
        """Return True if a consent exists and is not revoked."""
        return self.granted_on is not None and self.revoked_on is None


@dataclass(frozen=True)
class PatientView:
    """
    Master data of a patient as shown in the record (D04).

    attributes:
    - id, first_name, last_name, birth_date, sex, insurance_type,
      insurance_number, address, phone, email, emergency_contact:
      stored master data
    - age: age in completed years (GR-03)
    - consents: current consent per channel
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    first_name: str
    last_name: str
    birth_date: date
    sex: Sex
    insurance_type: InsuranceType
    insurance_number: str
    address: str | None
    phone: str | None
    email: str | None
    emergency_contact: str | None
    age: int
    consents: list[ConsentView]
    version: int


class PossibleDuplicateError(DomainError):
    """
    A person with the same name and date of birth exists (GR-04).

    attributes:
    - matches: existing persons with the same name and date of birth
    """

    default_message = (
        "Es gibt bereits eine Person mit gleichem Namen und Geburtsdatum."
    )

    def __init__(self, matches: list[PatientSummary]) -> None:
        """
        Create the warning with the existing persons.

        input arguments:
        - matches: existing persons with the same name and date of birth
        dependencies:
        - none
        output arguments:
        none
        """
        super().__init__()
        self.matches = matches


def _snapshot(patient: Patient) -> dict:
    """
    Describe the master data for the change history.

    input arguments:
    - patient: stored patient
    dependencies:
    - none
    output arguments:
    Content of the master data (dict)
    """
    return {
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "birth_date": patient.birth_date.isoformat(),
        "sex": patient.sex.value,
        "insurance_type": patient.insurance_type.value,
        "insurance_number": patient.insurance_number,
        "address": patient.address,
        "phone": patient.phone,
        "email": patient.email,
        "emergency_contact": patient.emergency_contact,
    }


def _consent_snapshot(consent: Consent) -> dict:
    """
    Describe a consent for the change history.

    input arguments:
    - consent: stored consent
    dependencies:
    - none
    output arguments:
    Content of the consent (dict)
    """
    return {
        "patient_id": consent.patient_id,
        "channel": consent.channel.value,
        "granted_on": consent.granted_on.isoformat(),
        "revoked_on": consent.revoked_on.isoformat()
        if consent.revoked_on
        else None,
    }


def _apply(patient: Patient, data: PatientData) -> None:
    """
    Copy checked master data into a stored patient.

    input arguments:
    - patient: stored or new patient
    - data: checked master data
    dependencies:
    - search_key
    output arguments:
    none
    """
    patient.first_name = data.first_name
    patient.last_name = data.last_name
    patient.birth_date = data.birth_date
    patient.sex = data.sex
    patient.insurance_type = data.insurance_type
    patient.insurance_number = data.insurance_number
    patient.address = data.address
    patient.phone = data.phone
    patient.email = data.email
    patient.emergency_contact = data.emergency_contact
    patient.search_name = search_key(f"{data.last_name} {data.first_name}")


def _current_consent(patient: Patient, channel: ContactChannel):
    """
    Return the latest consent of a channel.

    input arguments:
    - patient: stored patient with consents
    - channel: contact channel
    dependencies:
    - none
    output arguments:
    The latest consent of the channel, or None
    """
    consents = [c for c in patient.consents if c.channel is channel]
    return consents[-1] if consents else None


def patient_view(patient: Patient, today: date) -> PatientView:
    """
    Convert a stored patient into the view of the record header.

    input arguments:
    - patient: stored patient with consents
    - today: reference day of the age
    dependencies:
    - age_on, _current_consent
    output arguments:
    Record view (PatientView)
    """
    consents = []
    for channel in ContactChannel:
        current = _current_consent(patient, channel)
        consents.append(
            ConsentView(
                channel=channel,
                granted_on=current.granted_on if current else None,
                revoked_on=current.revoked_on if current else None,
            )
        )
    return PatientView(
        id=patient.id,
        first_name=patient.first_name,
        last_name=patient.last_name,
        birth_date=patient.birth_date,
        sex=patient.sex,
        insurance_type=patient.insurance_type,
        insurance_number=patient.insurance_number,
        address=patient.address,
        phone=patient.phone,
        email=patient.email,
        emergency_contact=patient.emergency_contact,
        age=age_on(patient.birth_date, today),
        consents=consents,
        version=patient.version,
    )


class PatientService:
    """Use cases for patient master data, consents and search."""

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

    def _summary(self, patient: Patient, today: date) -> PatientSummary:
        """
        Convert a stored patient into a search hit.

        input arguments:
        - patient: stored patient
        - today: reference day of the age
        dependencies:
        - age_on
        output arguments:
        Search hit (PatientSummary)
        """
        return PatientSummary(
            id=patient.id,
            first_name=patient.first_name,
            last_name=patient.last_name,
            birth_date=patient.birth_date,
            age=age_on(patient.birth_date, today),
            insurance_number=patient.insurance_number,
        )

    def _view(self, patient: Patient) -> PatientView:
        """
        Convert a stored patient into the record view.

        input arguments:
        - patient: stored patient with consents
        dependencies:
        - patient_view
        output arguments:
        Record view (PatientView)
        """
        return patient_view(patient, self.today())

    @staticmethod
    def _filter(term: str):
        """
        Build the condition of the search (US-04).

        Every word of the term must occur in the name, independent of
        upper and lower case and of the order of first and last name; a
        date of birth or an insurance number also finds the record.

        input arguments:
        - term: search term as entered, or empty for all persons
        dependencies:
        - search_key, parse_date
        output arguments:
        SQL condition, or None for all persons
        """
        if not term:
            return None
        words = search_key(term).split()
        conditions = [
            and_(
                *(
                    Patient.search_name.contains(word, autoescape=True)
                    for word in words
                )
            ),
            Patient.insurance_number.in_({term, term.upper()}),
        ]
        birth_date = parse_date(term)
        if birth_date is not None:
            conditions.append(Patient.birth_date == birth_date)
        return or_(*conditions)

    def find(self, term: str = "", page: int = 1) -> PatientPage:
        """
        List persons alphabetically, all or the hits of a search (D03).

        The list is ordered by last name, then first name (DIN 5007,
        AE-22) and split into pages of PAGE_SIZE entries (Ä-12).

        input arguments:
        - term: search term as entered, or empty for all persons
        - page: requested page, starting with 1
        dependencies:
        - _filter, NAME_COLLATION
        output arguments:
        Requested page, at most the last one (PatientPage)
        """
        condition = self._filter(term.strip())
        counting = select(func.count(Patient.id))
        listing = select(Patient).order_by(
            Patient.search_name.collate(NAME_COLLATION),
            Patient.birth_date,
            Patient.id,
        )
        if condition is not None:
            counting = counting.where(condition)
            listing = listing.where(condition)
        today = self.today()
        with self._database.unit_of_work() as uow:
            total = uow.session.scalar(counting)
            pages = max(1, -(-total // PAGE_SIZE))
            page = min(max(page, 1), pages)
            rows = uow.session.scalars(
                listing.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
            )
            entries = [self._summary(patient, today) for patient in rows]
        return PatientPage(
            entries=entries, page=page, pages=pages, total=total
        )

    def count(self) -> int:
        """
        Count the stored patients.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        Number of patients (int)
        """
        with self._database.unit_of_work() as uow:
            return uow.session.scalar(select(func.count(Patient.id)))

    def patient(self, user_id: int, patient_id: int) -> PatientView:
        """
        Open a patient record and record the access (NFA-03).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - add_access_entry
        output arguments:
        Record view (PatientView); raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = uow.session.get(Patient, patient_id)
            if patient is None:
                raise NotFoundError()
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.VIEWED_MASTER_DATA,
                self._clock(),
                patient_id=patient.id,
            )
            return self._view(patient)

    def _check(self, session, entered, patient_id=None) -> PatientData:
        """
        Check master data including the unique insurance number (GR-05).

        input arguments:
        - session: session of the running unit of work
        - entered: master data as entered
        - patient_id: patient being changed, or None when creating
        dependencies:
        - check_patient
        output arguments:
        Checked data; raises ValidationError
        """
        data, errors = check_patient(entered, self.today())
        if data is not None:
            query = select(func.count(Patient.id)).where(
                Patient.insurance_number == data.insurance_number
            )
            if patient_id is not None:
                query = query.where(Patient.id != patient_id)
            if session.scalar(query):
                errors["insurance_number"] = MSG_INSURANCE_TAKEN
        if errors:
            raise ValidationError(errors)
        return data

    def create(
        self,
        user_id: int,
        entered: PatientInput,
        confirm_duplicate: bool = False,
    ) -> int:
        """
        Create a patient with master data (US-02, GR-01 to GR-05).

        input arguments:
        - user_id: person creating the patient
        - entered: master data as entered
        - confirm_duplicate: True after the duplicate hint was confirmed
        dependencies:
        - record_change, add_access_entry
        output arguments:
        Primary key of the new patient; raises ValidationError or
        PossibleDuplicateError
        """
        with self._database.unit_of_work(write=True) as uow:
            data = self._check(uow.session, entered)
            if not confirm_duplicate:
                matches = [
                    self._summary(patient, self.today())
                    for patient in uow.session.scalars(
                        select(Patient).where(
                            Patient.birth_date == data.birth_date
                        )
                    )
                    if search_key(patient.first_name)
                    == search_key(data.first_name)
                    and search_key(patient.last_name)
                    == search_key(data.last_name)
                ]
                if matches:
                    raise PossibleDuplicateError(matches)
            now = self._clock()
            patient = Patient(created_at=now)
            _apply(patient, data)
            uow.session.add(patient)
            uow.session.flush()
            record_change(
                uow.session,
                user_id,
                ENTITY_PATIENT,
                patient.id,
                None,
                _snapshot(patient),
                now,
            )
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.PATIENT_CREATED,
                now,
                patient_id=patient.id,
            )
            return patient.id

    def update(
        self,
        user_id: int,
        patient_id: int,
        expected_version: int,
        entered: PatientInput,
    ) -> None:
        """
        Change master data (US-03, GR-07, GR-08).

        A changed date of birth or sex can change the applicable recall
        rules, so the recall check runs again for the person.

        input arguments:
        - user_id: person changing the data
        - patient_id: primary key of the patient
        - expected_version: version the form was opened with
        - entered: master data as entered
        dependencies:
        - ensure_version, record_change, add_access_entry, run_check
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = uow.session.get(Patient, patient_id)
            if patient is None:
                raise NotFoundError()
            ensure_version(patient, expected_version)
            data = self._check(uow.session, entered, patient_id)
            before = _snapshot(patient)
            _apply(patient, data)
            after = _snapshot(patient)
            if after == before:
                return
            now = self._clock()
            record_change(
                uow.session,
                user_id,
                ENTITY_PATIENT,
                patient.id,
                before,
                after,
                now,
            )
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.PATIENT_UPDATED,
                now,
                patient_id=patient.id,
            )
            run_check(uow.session, to_local(now).date(), now, [patient.id])

    def _change_consent(self, user_id, patient_id, channel, date_text, grant):
        """
        Record or revoke the consent of one channel (US-03).

        input arguments:
        - user_id: person recording the change
        - patient_id: primary key of the patient
        - channel: contact channel
        - date_text: day of the consent or revocation as entered
        - grant: True to record a consent, False to revoke it
        dependencies:
        - check_consent_date, record_change, add_access_entry
        output arguments:
        none; raises NotFoundError, ConflictError or ValidationError
        """
        field = f"consent_{channel.value}"
        with self._database.unit_of_work(write=True) as uow:
            patient = uow.session.get(Patient, patient_id)
            if patient is None:
                raise NotFoundError()
            current = _current_consent(patient, channel)
            active = current is not None and current.revoked_on is None
            if grant and active:
                raise ConflictError(_MSG_ALREADY_GRANTED)
            if not grant and not active:
                raise ConflictError(_MSG_NOT_GRANTED)
            day, problem = check_consent_date(
                date_text,
                self.today(),
                None if grant else current.granted_on,
            )
            if problem:
                raise ValidationError({field: problem})
            now = self._clock()
            if grant:
                consent = Consent(channel=channel, granted_on=day)
                patient.consents.append(consent)
                uow.session.flush()
                before = None
            else:
                consent = current
                before = _consent_snapshot(consent)
                consent.revoked_on = day
            record_change(
                uow.session,
                user_id,
                ENTITY_CONSENT,
                consent.id,
                before,
                _consent_snapshot(consent),
                now,
            )
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.CONSENT_CHANGED,
                now,
                patient_id=patient.id,
            )

    def grant_consent(
        self,
        user_id: int,
        patient_id: int,
        channel: ContactChannel,
        date_text: str,
    ) -> None:
        """
        Record a consent to be contacted (US-03).

        input arguments:
        - user_id: person recording the consent
        - patient_id: primary key of the patient
        - channel: contact channel
        - date_text: day of the consent as entered (TT.MM.JJJJ)
        dependencies:
        - _change_consent
        output arguments:
        none; raises NotFoundError, ConflictError or ValidationError
        """
        self._change_consent(user_id, patient_id, channel, date_text, True)

    def revoke_consent(
        self,
        user_id: int,
        patient_id: int,
        channel: ContactChannel,
        date_text: str,
    ) -> None:
        """
        Record the revocation of a consent (US-03).

        input arguments:
        - user_id: person recording the revocation
        - patient_id: primary key of the patient
        - channel: contact channel
        - date_text: day of the revocation as entered (TT.MM.JJJJ)
        dependencies:
        - _change_consent
        output arguments:
        none; raises NotFoundError, ConflictError or ValidationError
        """
        self._change_consent(user_id, patient_id, channel, date_text, False)
