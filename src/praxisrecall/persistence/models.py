"""
Persistent classes of PraxisRecall.

The business objects of the specification (data model, chapter 2) are
added iteration by iteration. SystemInfo holds technical data of the
installation. UserAccount, AccessLogEntry and ChangeRecord implement the
classes Benutzer, Zugriffsprotokolleintrag and Änderungseintrag of the
data model.
"""

from datetime import date, datetime, time
from enum import StrEnum
from typing import Any

from sqlalchemy import DDL, Enum, ForeignKey, Index, String, Text, event, text
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    declared_attr,
    mapped_column,
    relationship,
)

from praxisrecall.domain.appointments import AppointmentKind, AppointmentStatus
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.family_history import FamilyCondition, Relative
from praxisrecall.domain.patients import ContactChannel, InsuranceType, Sex
from praxisrecall.domain.recall import HintKind, HintStatus
from praxisrecall.domain.record import DiagnosisKind
from praxisrecall.domain.risk_factors import RiskKind
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.versioning import VersionedMixin

#: Version of the database schema; increased with every schema change.
#: Version 9 splits the names of user accounts (Ä-28, migrations.py).
#: Version 10 indexes protocol and history by person (Ä-33, AE-35).
#: Version 11 adds refusals of measures and links hints to them (US-31,
#: Ä-34, AE-36).
#: Version 12 adds the switch of the keyboard shortcuts to accounts
#: (Ä-05, AE-38).
#: Version 13 adds the risk factors of the record (US-24, Ä-37, AE-39).
#: Version 14 adds the family history of the record (US-25, Ä-38, AE-40).
SCHEMA_VERSION = 14


def _enum_column(enum_class: type[StrEnum]) -> Enum:
    """
    Create a column type that stores the values of a string enum.

    input arguments:
    - enum_class: enumeration with string values
    dependencies:
    - none
    output arguments:
    SQLAlchemy column type (Enum)
    """
    return Enum(
        enum_class,
        native_enum=False,
        length=40,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


class Base(DeclarativeBase):
    """Declarative base class of all persistent classes."""


class SystemInfo(Base):
    """
    Technical data of the installation (exactly one row).

    The schema version prepares later updates of the database. The
    start counter shows that the data survive restarts, crashes and
    updates of the program (NFA-24).

    attributes:
    - id: primary key, always 1
    - schema_version: version of the database schema
    - first_start_at: first start, i.e. creation of the database (UTC)
    - last_start_at: latest start (UTC)
    - start_count: number of starts so far
    """

    __tablename__ = "system_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    schema_version: Mapped[int]
    first_start_at: Mapped[datetime]
    last_start_at: Mapped[datetime]
    start_count: Mapped[int]


class UserAccount(VersionedMixin, Base):
    """
    User account of a member of the practice staff (Benutzer).

    Accounts are deactivated instead of deleted (GR-25). Passwords are
    stored as salted hashes only (NFA-01).

    attributes:
    - id: primary key
    - username: unique login name vorname.nachname in lower case (Ä-28)
    - title: academic title such as "Dr.", or None
    - first_name: first name
    - last_name: last name
    - display_name: title, first and last name as shown in the navigation
    - role: role according to the permission matrix
    - active: False for deactivated accounts
    - password_hash: salted hash of the password
    - must_change_password: True until the initial password is changed
    - is_test_account: True for the test accounts of US-21
    - failed_attempts: failed logins since the last success or lock
    - locked_until: end of a lock after failed logins (UTC), or None
    - created_at: creation of the account (UTC)
    - shortcuts_enabled: False if the person switched off the keyboard
      shortcuts of the navigation (Ä-05, AE-38)
    """

    __tablename__ = "user_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    title: Mapped[str | None] = mapped_column(String(10))
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    display_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(_enum_column(Role))
    active: Mapped[bool]
    password_hash: Mapped[str] = mapped_column(String(300))
    must_change_password: Mapped[bool]
    is_test_account: Mapped[bool]
    failed_attempts: Mapped[int]
    locked_until: Mapped[datetime | None]
    created_at: Mapped[datetime]
    shortcuts_enabled: Mapped[bool] = mapped_column(
        default=True, server_default=text("1")
    )


class AccessLogEntry(Base):
    """
    Entry of the access protocol (Zugriffsprotokolleintrag, NFA-03).

    Entries are immutable (GR-26); database triggers reject every
    change and deletion.

    attributes:
    - id: primary key
    - occurred_at: point in time of the access (UTC)
    - user_id: user account that performed the action
    - action: recorded action
    - patient_id: affected patient record, or None; the foreign key
      follows with the patient table in iteration 1

    The index by person serves the list of recently opened records
    (Ä-33, AE-35).
    """

    __tablename__ = "access_log"
    __table_args__ = (Index("ix_access_log_user", "user_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime]
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    action: Mapped[AccessAction] = mapped_column(_enum_column(AccessAction))
    patient_id: Mapped[int | None]


class Patient(VersionedMixin, Base):
    """
    Person treated in the practice (Patient, US-02, GR-01 to GR-05).

    The age is not stored but computed (GR-03). The column search_name
    holds the folded name for the search (US-04).

    attributes:
    - id: primary key
    - first_name, last_name: names
    - birth_date: date of birth
    - sex: sex
    - insurance_type: kind of insurance
    - insurance_number: insurance number, unique in the practice (GR-05)
    - address, phone, email, emergency_contact: optional details
    - search_name: folded "last name first name" for the search
    - created_at: point in time of the creation (UTC)
    - consents: consents to be contacted (US-03)
    - diagnoses, allergies, medications: entries of the record
    - vital_signs, vaccinations, exams: further entries of the record
    - risk_factors: smoking and alcohol with their course (US-24)
    - family_history: diseases of relatives (US-25)
    - refusals: refused measures (US-31)
    - appointments: appointments of the patient (US-12)
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "patient"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    birth_date: Mapped[date] = mapped_column(index=True)
    sex: Mapped[Sex] = mapped_column(_enum_column(Sex))
    insurance_type: Mapped[InsuranceType] = mapped_column(
        _enum_column(InsuranceType)
    )
    insurance_number: Mapped[str] = mapped_column(String(20), unique=True)
    address: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(200))
    emergency_contact: Mapped[str | None] = mapped_column(String(200))
    search_name: Mapped[str] = mapped_column(String(130), index=True)
    created_at: Mapped[datetime]
    consents: Mapped[list["Consent"]] = relationship(
        back_populates="patient", order_by="Consent.id"
    )
    diagnoses: Mapped[list["Diagnosis"]] = relationship(
        order_by="Diagnosis.id"
    )
    allergies: Mapped[list["Allergy"]] = relationship(order_by="Allergy.id")
    medications: Mapped[list["Medication"]] = relationship(
        order_by="Medication.id"
    )
    vital_signs: Mapped[list["VitalSign"]] = relationship(
        order_by="VitalSign.measured_at"
    )
    risk_factors: Mapped[list["RiskFactor"]] = relationship(
        order_by="RiskFactor.id"
    )
    family_history: Mapped[list["FamilyHistoryEntry"]] = relationship(
        order_by="FamilyHistoryEntry.id"
    )
    vaccinations: Mapped[list["Vaccination"]] = relationship(
        order_by="Vaccination.performed_on", viewonly=True
    )
    exams: Mapped[list["PreventiveExam"]] = relationship(
        order_by="PreventiveExam.performed_on", viewonly=True
    )
    refusals: Mapped[list["MeasureRefusal"]] = relationship(
        order_by="MeasureRefusal.id", viewonly=True
    )
    appointments: Mapped[list["Appointment"]] = relationship(
        order_by="Appointment.starts_at", viewonly=True
    )


class Consent(VersionedMixin, Base):
    """
    Consent to be contacted by e-mail or SMS (Einwilligung, US-03).

    A revoked consent stays stored; a new consent creates a new entry.

    attributes:
    - id: primary key
    - patient_id: patient who gave the consent
    - channel: contact channel
    - granted_on: day of the consent
    - revoked_on: day of the revocation, or None
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "consent"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    channel: Mapped[ContactChannel] = mapped_column(
        _enum_column(ContactChannel)
    )
    granted_on: Mapped[date]
    revoked_on: Mapped[date | None]
    patient: Mapped[Patient] = relationship(back_populates="consents")


class Diagnosis(VersionedMixin, Base):
    """
    Diagnosis with ICD-10 code (Diagnose, US-06, GR-09).

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - icd10_code: ICD-10 code, e.g. "E11.9"
    - designation: name of the diagnosis
    - kind: acute or chronic
    - diagnosed_on: day of the diagnosis
    - closed_on: day the diagnosis was closed, or None while open
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "diagnosis"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    icd10_code: Mapped[str] = mapped_column(String(6), index=True)
    designation: Mapped[str] = mapped_column(String(200))
    kind: Mapped[DiagnosisKind] = mapped_column(_enum_column(DiagnosisKind))
    diagnosed_on: Mapped[date]
    closed_on: Mapped[date | None]


class Allergy(VersionedMixin, Base):
    """
    Allergy or intolerance (Allergie, US-07, GR-13, GR-34).

    The entry with the trigger "keine bekannt" documents that no
    allergies are known.

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - trigger: substance that triggers the reaction
    - reaction: observed reaction, or None
    - recorded_on: day of the entry
    - lifted_on: day the entry was lifted, or None
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "allergy"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    trigger: Mapped[str] = mapped_column(String(200))
    reaction: Mapped[str | None] = mapped_column(String(200))
    recorded_on: Mapped[date]
    lifted_on: Mapped[date | None]


class Medication(VersionedMixin, Base):
    """
    Medication of a patient (Medikation, US-08, GR-10, GR-32).

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - substance, dosage, schedule: active substance, dosage, schedule
    - start_date: first day
    - end_date: last day, or None
    - prescribed_by_id: prescribing doctor of the practice, or None
    - external_source: prescribing place outside the practice, or None
    - prescribed_by: prescribing doctor
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "medication"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    substance: Mapped[str] = mapped_column(String(200))
    dosage: Mapped[str] = mapped_column(String(200))
    schedule: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    prescribed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id")
    )
    external_source: Mapped[str | None] = mapped_column(String(100))
    prescribed_by: Mapped[UserAccount | None] = relationship()


class VitalSign(VersionedMixin, Base):
    """
    Measurement of vital signs (Vitalwert, US-09).

    The body mass index is derived from weight and the latest height
    and therefore not stored (GR-11).

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - measured_at: point in time of the measurement (UTC)
    - height_cm, weight_kg: height and weight, or None
    - systolic, diastolic: blood pressure in mmHg, or None
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "vital_sign"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    measured_at: Mapped[datetime]
    height_cm: Mapped[float | None]
    weight_kg: Mapped[float | None]
    systolic: Mapped[int | None]
    diastolic: Mapped[int | None]


class RiskFactor(VersionedMixin, Base):
    """
    Entry of a risk factor (Risikofaktor, US-24).

    An entry applies from its beginning to the beginning of the next
    entry of the same kind (GR-38). Entries are not deleted; corrections
    stay visible in the change history (GR-07).

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - kind: smoking or alcohol
    - amount: cigarettes per day or standard glasses per week
    - since: beginning as ISO 8601 date of its precision, e.g. "2005",
      "2020-03" or "2024-06-12", or None for the amount 0 since birth
      (AE-39)
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "risk_factor"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    kind: Mapped[RiskKind] = mapped_column(_enum_column(RiskKind))
    amount: Mapped[int]
    since: Mapped[str | None] = mapped_column(String(10))


class FamilyHistoryEntry(VersionedMixin, Base):
    """
    Entry of the family history (Familienanamnese, US-25, GR-40, GR-41).

    The entry without relative and with the disease "none_known"
    documents that no diseases in the family are known. Entries are not
    deleted but lifted with a date, e.g. if one proves wrong (GR-41).

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - relative: relative who had the disease, or None for "keine bekannt"
    - condition: disease from the list (AE-40)
    - designation: name of another disease or an addition, or None
    - onset_age: age of the relative at onset in years, or None
    - recorded_on: day of the entry
    - lifted_on: day the entry was lifted, or None
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "family_history_entry"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    relative: Mapped[Relative | None] = mapped_column(_enum_column(Relative))
    condition: Mapped[FamilyCondition] = mapped_column(
        _enum_column(FamilyCondition)
    )
    designation: Mapped[str | None] = mapped_column(String(100))
    onset_age: Mapped[int | None]
    recorded_on: Mapped[date]
    lifted_on: Mapped[date | None]


class PerformedMeasure(VersionedMixin, Base):
    """
    Performed preventive measure (Durchgeführte Maßnahme), abstract.

    Vaccinations and examinations share one table (single table
    inheritance, AE-21). The recall check finds the latest measure of a
    code without distinguishing between the two kinds.

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - kind: "vaccination" or "exam"
    - measure_code: code that links the measure to recall rules
    - performed_on: day of the measure
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "performed_measure"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    measure_code: Mapped[str] = mapped_column(String(40), index=True)
    performed_on: Mapped[date]

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        """
        Combine optimistic locking with single table inheritance.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        Mapper arguments of the persistent class (dict)
        """
        return {
            "version_id_col": cls.version,
            "polymorphic_on": cls.kind,
            "polymorphic_abstract": True,
        }


class Vaccination(PerformedMeasure):
    """
    Vaccination (Impfung, US-10, GR-32).

    attributes:
    - vaccine: vaccine used
    - batch_number: batch number, or None for external vaccinations
    - vaccinated_by_id: doctor responsible for the vaccination
      (§ 22 IfSG, AE-24), or None
    - external_source: place outside the practice, or None
    - vaccinated_by: responsible doctor
    """

    __mapper_args__ = {"polymorphic_identity": "vaccination"}

    vaccine: Mapped[str | None] = mapped_column(String(200))
    batch_number: Mapped[str | None] = mapped_column(String(20))
    vaccinated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.id")
    )
    external_source: Mapped[str | None] = mapped_column(String(100))
    vaccinated_by: Mapped[UserAccount | None] = relationship()


class PreventiveExam(PerformedMeasure):
    """
    Preventive or follow-up examination (Vorsorgeuntersuchung, US-11).

    attributes:
    - result: result of the examination, up to 2,000 characters
    """

    __mapper_args__ = {"polymorphic_identity": "exam"}

    result: Mapped[str | None] = mapped_column(Text)


class MeasureRefusal(VersionedMixin, Base):
    """
    Refusal of a due measure after being informed (Ablehnung, US-31).

    The refusal is an entry of the record (§ 630f Abs. 2 S. 1 BGB). Until
    the follow-up day the hints of its measure code rest with the status
    "abgelehnt" (GR-35). Refusals are never deleted; a withdrawal is
    documented with its day.

    attributes:
    - id: primary key
    - patient_id: patient of the record
    - measure_code: code of the refused measure, as in the recall rules
    - refused_on: day of the refusal
    - follow_up_on: day the measure is due again (Wiedervorlage)
    - explanation: content of the information and reasons of the person
    - informed_by_id: doctor who informed the person and documented it
    - withdrawn_on: day the person withdrew the refusal, or None
    - informed_by: that doctor
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "measure_refusal"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    measure_code: Mapped[str] = mapped_column(String(40))
    refused_on: Mapped[date]
    follow_up_on: Mapped[date]
    explanation: Mapped[str] = mapped_column(Text)
    informed_by_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    withdrawn_on: Mapped[date | None]
    informed_by: Mapped[UserAccount] = relationship()


class OfficeHour(Base):
    """
    Window of the office hours of a doctor (Sprechzeit, US-12).

    Times are local wall-clock times. Changes only affect appointments
    booked afterwards (GR-30).

    attributes:
    - id: primary key
    - doctor_id: doctor offering appointments in the window
    - weekday: 0 for Monday to 6 for Sunday
    - starts: local beginning of the window
    - ends: local end of the window
    """

    __tablename__ = "office_hour"

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.id"), index=True
    )
    weekday: Mapped[int]
    starts: Mapped[time]
    ends: Mapped[time]


class Appointment(VersionedMixin, Base):
    """
    Appointment of a patient with a doctor (Termin, US-12, GR-14 to GR-18).

    Appointments are never deleted but cancelled or completed (GR-17).

    attributes:
    - id: primary key
    - patient_id: patient of the appointment
    - doctor_id: treating doctor
    - starts_at: beginning (UTC)
    - duration_minutes: duration in minutes (5 to 120)
    - kind: kind of appointment
    - status: planned, completed or cancelled
    - created_at: point in time of the booking (UTC)
    - patient: patient of the appointment
    - doctor: treating doctor
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "appointment"
    __table_args__ = (
        Index("ix_appointment_doctor_start", "doctor_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    doctor_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    starts_at: Mapped[datetime]
    duration_minutes: Mapped[int]
    kind: Mapped[AppointmentKind] = mapped_column(
        _enum_column(AppointmentKind)
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        _enum_column(AppointmentStatus)
    )
    created_at: Mapped[datetime]
    patient: Mapped[Patient] = relationship()
    doctor: Mapped[UserAccount] = relationship()


class RecallRule(VersionedMixin, Base):
    """
    Configurable rule for whom and when a measure is due (Recall-Regel).

    The administration maintains the rules without changing the program
    (US-16); deactivated rules create no hints (GR-24).

    attributes:
    - id: primary key; shown as RR-01, RR-02, ...
    - name: name of the measure
    - measure_code: code that links the rule to performed measures
    - min_age, max_age: age limits in years; max_age None without limit
    - sex: required sex, or None for all persons
    - icd10_prefix: prefix of a required open diagnosis, or None
    - interval_months: months between two measures, or None for
      one-time rules
    - appointment_kind: kind of appointment booked from a hint (US-15)
    - one_time: True if the measure is performed once in the age range
    - due_without_prior_event: True if the measure is due without a
      prior measure (GR-20)
    - active: False for deactivated rules
    - created_at: point in time of the creation (UTC)
    - version: version for the optimistic lock (GR-08)
    """

    __tablename__ = "recall_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    measure_code: Mapped[str] = mapped_column(String(40))
    min_age: Mapped[int]
    max_age: Mapped[int | None]
    sex: Mapped[Sex | None] = mapped_column(_enum_column(Sex))
    icd10_prefix: Mapped[str | None] = mapped_column(String(3))
    interval_months: Mapped[int | None]
    appointment_kind: Mapped[AppointmentKind] = mapped_column(
        _enum_column(AppointmentKind)
    )
    one_time: Mapped[bool]
    due_without_prior_event: Mapped[bool]
    active: Mapped[bool]
    created_at: Mapped[datetime]

    @property
    def key(self) -> str:
        """Return the identifier shown to users, e.g. "RR-03"."""
        return f"RR-{self.id:02d}"


class RecallHint(Base):
    """
    Result of the recall check for a person and a rule (Fälligkeitshinweis).

    A partial unique index allows at most one hint that is not closed per
    person and rule (GR-33), even if several workstations start the
    check at the same time (NFA-16).

    attributes:
    - id: primary key
    - patient_id: person the hint is about
    - rule_id: recall rule that created the hint
    - kind: due, overdue or incomplete data (Hinweistyp)
    - status: open, planned, declined or closed (Hinweisstatus)
    - due_on: due date, or None for incomplete data
    - reason: German explanation from rule, prior event and interval
    - appointment_id: appointment booked from the hint (GR-23), or None
    - refusal_id: refusal that lets the hint rest (GR-35), or None
    - created_at: point in time of the creation (UTC)
    - closed_at: point in time the hint was closed (UTC), or None
    - patient, rule, appointment, refusal: related objects
    """

    __tablename__ = "recall_hint"
    __table_args__ = (
        Index(
            "uq_recall_hint_open",
            "patient_id",
            "rule_id",
            unique=True,
            sqlite_where=text("status != 'closed'"),
        ),
        Index("ix_recall_hint_status_kind", "status", "kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient.id"), index=True
    )
    rule_id: Mapped[int] = mapped_column(ForeignKey("recall_rule.id"))
    kind: Mapped[HintKind] = mapped_column(_enum_column(HintKind))
    status: Mapped[HintStatus] = mapped_column(_enum_column(HintStatus))
    due_on: Mapped[date | None]
    reason: Mapped[str] = mapped_column(String(300))
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointment.id")
    )
    refusal_id: Mapped[int | None] = mapped_column(
        ForeignKey("measure_refusal.id")
    )
    created_at: Mapped[datetime]
    closed_at: Mapped[datetime | None]
    patient: Mapped[Patient] = relationship()
    rule: Mapped[RecallRule] = relationship()
    appointment: Mapped[Appointment | None] = relationship()
    refusal: Mapped[MeasureRefusal | None] = relationship()


class ChangeRecord(Base):
    """
    Entry of the change history (Änderungseintrag, GR-07, NFA-04).

    Every creation and change of a tracked entry stores the old and the
    new content as JSON, the point in time and the changing person. The
    history is generic, so all kinds of entries share one table.
    Entries are immutable (GR-26).

    attributes:
    - id: primary key
    - changed_at: point in time of the change (UTC)
    - user_id: user account that made the change
    - entity_type: kind of the changed entry, e.g. "user_account"
    - entity_id: primary key of the changed entry
    - old_content: content before the change as JSON, None at creation
    - new_content: content after the change as JSON
    """

    __tablename__ = "change_record"
    __table_args__ = (
        Index("ix_change_record_entity", "entity_type", "entity_id"),
        # Recently changed rules and accounts (Ä-33, AE-35).
        Index("ix_change_record_user", "user_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    changed_at: Mapped[datetime]
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int]
    old_content: Mapped[str | None] = mapped_column(Text)
    new_content: Mapped[str] = mapped_column(Text)


_IMMUTABLE_MESSAGE = "Protokolleinträge sind unveränderlich (GR-26)."


def _make_immutable(table) -> None:
    """
    Add triggers that reject every UPDATE and DELETE on a table (GR-26).

    input arguments:
    - table: SQLAlchemy table of a protocol
    dependencies:
    - none
    output arguments:
    none
    """
    for operation in ("UPDATE", "DELETE"):
        event.listen(
            table,
            "after_create",
            DDL(
                f"CREATE TRIGGER {table.name}_no_{operation.lower()} "
                f"BEFORE {operation} ON {table.name} "
                f"BEGIN SELECT RAISE(ABORT, '{_IMMUTABLE_MESSAGE}'); END"
            ),
        )


_make_immutable(AccessLogEntry.__table__)
_make_immutable(ChangeRecord.__table__)
