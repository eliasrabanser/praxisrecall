"""
Change history of the medical record (US-18, D06, GR-07).

The history shows every version of an entry with point in time and
changing person; the original content stays visible. There is no way to
change or delete the history (GR-26). Only doctors may read it
(table 7).
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, func, or_, select

from praxisrecall.domain.appointments import AppointmentKind, AppointmentStatus
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.errors import NotFoundError
from praxisrecall.domain.family_history import (
    FamilyCondition,
    Relative,
    condition_text,
)
from praxisrecall.domain.measures import measure_label
from praxisrecall.domain.patients import ContactChannel, InsuranceType, Sex
from praxisrecall.domain.record import DiagnosisKind
from praxisrecall.domain.risk_factors import RiskKind, since_text
from praxisrecall.persistence.models import (
    Allergy,
    Appointment,
    ChangeRecord,
    Consent,
    Diagnosis,
    FamilyHistoryEntry,
    MeasureRefusal,
    Medication,
    PreventiveExam,
    RiskFactor,
    UserAccount,
    Vaccination,
    VitalSign,
)
from praxisrecall.services.record_base import RecordHeader, RecordServiceBase
from praxisrecall.services.rule_service import rule_measure_names

#: Entries per page of the record history.
PAGE_SIZE = 50
#: Address part of each kind of entry and the kind in the history.
SLUGS = {
    "stammdaten": "patient",
    "einwilligung": "consent",
    "diagnose": "diagnosis",
    "allergie": "allergy",
    "medikation": "medication",
    "vitalwerte": "vital_sign",
    "risikofaktor": "risk_factor",
    "familienanamnese": "family_history",
    "impfung": "vaccination",
    "vorsorge": "exam",
    "ablehnung": "refusal",
    "termin": "appointment",
}
ENTITY_SLUGS = {entity: slug for slug, entity in SLUGS.items()}
ENTITY_LABELS = {
    "patient": "Stammdaten",
    "consent": "Einwilligung",
    "diagnosis": "Diagnose",
    "allergy": "Allergie",
    "medication": "Medikation",
    "vital_sign": "Vitalwerte",
    "risk_factor": "Risikofaktor",
    "family_history": "Familienanamnese",
    "vaccination": "Impfung",
    "exam": "Vorsorgeuntersuchung",
    "refusal": "Ablehnung",
    "appointment": "Termin",
}
_MODELS = {
    "consent": Consent,
    "diagnosis": Diagnosis,
    "allergy": Allergy,
    "medication": Medication,
    "vital_sign": VitalSign,
    "risk_factor": RiskFactor,
    "family_history": FamilyHistoryEntry,
    "vaccination": Vaccination,
    "exam": PreventiveExam,
    "refusal": MeasureRefusal,
    "appointment": Appointment,
}
#: German labels of the fields, in the order of display.
FIELD_LABELS = {
    "patient": {
        "first_name": "Vorname",
        "last_name": "Nachname",
        "birth_date": "Geburtsdatum",
        "sex": "Geschlecht",
        "insurance_type": "Versicherungsart",
        "insurance_number": "Versichertennummer",
        "address": "Adresse",
        "phone": "Telefon",
        "email": "E-Mail",
        "emergency_contact": "Notfallkontakt",
    },
    "consent": {
        "channel": "Kanal",
        "granted_on": "Erteilt am",
        "revoked_on": "Widerrufen am",
    },
    "diagnosis": {
        "icd10_code": "ICD-10-Code",
        "designation": "Bezeichnung",
        "kind": "Art",
        "diagnosed_on": "Festgestellt am",
        "closed_on": "Abgeschlossen am",
    },
    "allergy": {
        "trigger": "Auslöser",
        "reaction": "Reaktion",
        "recorded_on": "Erfasst am",
        "lifted_on": "Aufgehoben am",
    },
    "medication": {
        "substance": "Wirkstoff",
        "dosage": "Dosierung",
        "schedule": "Einnahmeschema",
        "start_date": "Startdatum",
        "end_date": "Enddatum",
        "prescribed_by_id": "Verordnet von",
        "external_source": "Externe Stelle",
    },
    "vital_sign": {
        "measured_at": "Gemessen am",
        "height_cm": "Größe in cm",
        "weight_kg": "Gewicht in kg",
        "systolic": "Blutdruck systolisch",
        "diastolic": "Blutdruck diastolisch",
    },
    "risk_factor": {
        "kind": "Art",
        "amount": "Menge",
        "since": "Seit",
    },
    "family_history": {
        "relative": "Verwandtschaft",
        "condition": "Erkrankung",
        "designation": "Bezeichnung",
        "onset_age": "Erkrankungsalter",
        "recorded_on": "Erfasst am",
        "lifted_on": "Aufgehoben am",
    },
    "vaccination": {
        "measure_code": "Maßnahme",
        "performed_on": "Impfdatum",
        "vaccine": "Impfstoff",
        "batch_number": "Chargennummer",
        "vaccinated_by_id": "Impfverantwortlich",
        "external_source": "Externe Stelle",
    },
    "exam": {
        "measure_code": "Maßnahme",
        "performed_on": "Datum",
        "result": "Ergebnis",
    },
    "refusal": {
        "measure_code": "Maßnahme",
        "refused_on": "Abgelehnt am",
        "follow_up_on": "Wiedervorlage am",
        "explanation": "Aufklärung und Begründung",
        "informed_by_id": "Aufgeklärt von",
        "withdrawn_on": "Zurückgenommen am",
    },
    "appointment": {
        "starts_at": "Beginn",
        "duration_minutes": "Dauer in Minuten",
        "kind": "Terminart",
        "status": "Status",
        "doctor_id": "Ärzt:in",
    },
}
_ENUMS = {
    "sex": Sex,
    "insurance_type": InsuranceType,
    "channel": ContactChannel,
    "kind": DiagnosisKind,
}
#: Enumerations whose field name has another meaning in other entries.
_ENTITY_ENUMS = {
    ("appointment", "kind"): AppointmentKind,
    ("appointment", "status"): AppointmentStatus,
    ("risk_factor", "kind"): RiskKind,
    ("family_history", "relative"): Relative,
    ("family_history", "condition"): FamilyCondition,
}


def is_person_field(field: str) -> bool:
    """
    Check whether a field refers to a user account of the practice.

    input arguments:
    - field: name of the field
    dependencies:
    - none
    output arguments:
    True for prescribing, responsible and treating persons
    """
    return field.endswith("_by_id") or field == "doctor_id"


_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
#: Month of a beginning of a risk factor (AE-39).
_MONTH = re.compile(r"\d{4}-\d{2}")


@dataclass(frozen=True)
class FieldValue:
    """
    One field of a version or change.

    attributes:
    - label: German name of the field
    - old: value before the change as text, or None at creation
    - new: value after the change as text
    - changed: True if the value differs from the previous version
    """

    label: str
    old: str | None
    new: str
    changed: bool


@dataclass(frozen=True)
class ChangeView:
    """
    One change of the record (register "Änderungshistorie").

    attributes:
    - changed_at: point in time of the change (UTC)
    - user_name: changing person
    - entity_label: kind of entry, e.g. "Diagnose"
    - slug, entity_id: address of the versions of the entry (D06)
    - description: short description of the entry
    - created: True if the entry was created
    - fields: changed fields (all fields at creation)
    """

    changed_at: datetime
    user_name: str
    entity_label: str
    slug: str
    entity_id: int
    description: str
    created: bool
    fields: list[FieldValue]


@dataclass(frozen=True)
class HistoryPage:
    """
    One page of the record history, newest first.

    attributes:
    - header: record header
    - changes: changes on this page
    - page, pages, total: position and size of the history
    """

    header: RecordHeader
    changes: list[ChangeView]
    page: int
    pages: int
    total: int


@dataclass(frozen=True)
class VersionView:
    """
    One version of an entry (D06).

    attributes:
    - number: number of the version, starting with 1
    - changed_at: point in time of the version (UTC)
    - user_name: person who created the version
    - created: True for the original version
    - fields: all fields of the version
    """

    number: int
    changed_at: datetime
    user_name: str
    created: bool
    fields: list[FieldValue]


@dataclass(frozen=True)
class EntryHistory:
    """
    All versions of one entry (D06, US-18).

    attributes:
    - header: record header
    - entity_label: kind of entry
    - description: short description of the entry
    - versions: versions in chronological order
    """

    header: RecordHeader
    entity_label: str
    description: str
    versions: list[VersionView]


def display(
    field: str,
    value,
    names: dict[int, str],
    entity: str = "",
    measures: Mapping[str, str] | None = None,
) -> str:
    """
    Turn a stored value into readable German text.

    input arguments:
    - field: name of the field
    - value: value from the change history (JSON)
    - names: names of user accounts by primary key
    - entity: kind of entry, for fields with different meanings
    - measures: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - to_local, measure_label, enumerations of the domain
    output arguments:
    Text for display (str), "–" for missing values
    """
    if value is None or value == "":
        return "–"
    if is_person_field(field):
        return names.get(value, f"Konto {value}")
    if (entity, field) in _ENTITY_ENUMS:
        return _ENTITY_ENUMS[(entity, field)](value).label
    if field in _ENUMS:
        return _ENUMS[field](value).label
    if field == "measure_code":
        name = measure_label(value, measures)
        return value if name == value else f"{name} ({value})"
    if isinstance(value, bool):
        return "ja" if value else "nein"
    if isinstance(value, float):
        text = str(int(value)) if value == int(value) else str(value)
        return text.replace(".", ",")
    if isinstance(value, str) and _DATE.fullmatch(value):
        return f"{value[8:10]}.{value[5:7]}.{value[0:4]}"
    if isinstance(value, str) and _MONTH.fullmatch(value):
        return f"{value[5:7]}.{value[0:4]}"
    if isinstance(value, str) and _DATE.match(value) and "T" in value:
        moment = to_local(datetime.fromisoformat(value))
        return moment.strftime("%d.%m.%Y, %H:%M Uhr")
    return str(value)


def describe(
    entity: str, content: dict, measures: Mapping[str, str] | None = None
) -> str:
    """
    Describe an entry briefly, e.g. "E11.9 Diabetes mellitus Typ 2".

    input arguments:
    - entity: kind of entry
    - content: content of the entry from the change history
    - measures: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - display
    output arguments:
    Short description (str)
    """
    if entity == "patient":
        return f"{content['last_name']}, {content['first_name']}"
    if entity == "consent":
        return display("channel", content["channel"], {})
    if entity == "diagnosis":
        return f"{content['icd10_code']} {content['designation']}"
    if entity == "allergy":
        return content["trigger"]
    if entity == "medication":
        return f"{content['substance']} {content['dosage']}"
    if entity == "vital_sign":
        return display("measured_at", content["measured_at"], {})
    if entity == "risk_factor":
        kind = RiskKind(content["kind"])
        text = f"{kind.label}, {kind.quantity(content['amount'])}"
        if content["since"] is None:
            return text
        return f"{text} seit {since_text(content['since'])}"
    if entity == "family_history":
        condition = FamilyCondition(content["condition"])
        if content["relative"] is None:
            return condition.label
        relative = Relative(content["relative"]).label
        return (
            f"{relative}, {condition_text(condition, content['designation'])}"
        )
    if entity == "appointment":
        kind = AppointmentKind(content["kind"]).label
        return f"{kind} am {display('starts_at', content['starts_at'], {})}"
    return measure_label(content["measure_code"], measures)


def _fields(entity, old, new, names, created, measures) -> list[FieldValue]:
    """
    Compare two contents field by field.

    input arguments:
    - entity: kind of entry
    - old: content before, or None
    - new: content after
    - names: names of user accounts by primary key
    - created: True to list all fields of a new entry
    - measures: names of measure codes of the recall rules (Ä-27)
    dependencies:
    - display, FIELD_LABELS
    output arguments:
    Fields with old and new text (list)
    """
    result = []
    for field, label in FIELD_LABELS[entity].items():
        before = None if old is None else old.get(field)
        after = new.get(field)
        changed = old is None or before != after
        if created or changed:
            result.append(
                FieldValue(
                    label=label,
                    old=None
                    if old is None
                    else display(field, before, names, entity, measures),
                    new=display(field, after, names, entity, measures),
                    changed=changed,
                )
            )
    return result


class HistoryService(RecordServiceBase):
    """Use cases of the change history of a record (US-18)."""

    @staticmethod
    def _belongs_to(patient_id: int):
        """
        Select the change records of all entries of one record.

        input arguments:
        - patient_id: primary key of the patient
        dependencies:
        - _MODELS
        output arguments:
        SQL condition on ChangeRecord
        """
        return or_(
            and_(
                ChangeRecord.entity_type == "patient",
                ChangeRecord.entity_id == patient_id,
            ),
            *(
                and_(
                    ChangeRecord.entity_type == entity,
                    ChangeRecord.entity_id.in_(
                        select(model.id).where(model.patient_id == patient_id)
                    ),
                )
                for entity, model in _MODELS.items()
            ),
        )

    @staticmethod
    def _names(session, records) -> dict[int, str]:
        """
        Load the names of all persons that appear in change records.

        input arguments:
        - session: session of the running unit of work
        - records: change records with contents
        dependencies:
        - none
        output arguments:
        Names of user accounts by primary key (dict)
        """
        ids = {record.user_id for record in records}
        for record in records:
            for text in (record.old_content, record.new_content):
                content = json.loads(text) if text else {}
                ids.update(
                    value
                    for field, value in content.items()
                    if is_person_field(field) and value is not None
                )
        rows = session.execute(
            select(UserAccount.id, UserAccount.display_name).where(
                UserAccount.id.in_(ids)
            )
        )
        return {row.id: row.display_name for row in rows}

    def record_history(
        self, user_id: int, patient_id: int, page: int = 1
    ) -> HistoryPage:
        """
        Open the history of all entries of a record, newest first.

        input arguments:
        - user_id: doctor opening the history
        - patient_id: primary key of the patient
        - page: requested page, starting with 1
        dependencies:
        - _open, _header, _belongs_to, _fields, rule_measure_names
        output arguments:
        Page of the history; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_HISTORY
            )
            condition = self._belongs_to(patient_id)
            total = uow.session.scalar(
                select(func.count(ChangeRecord.id)).where(condition)
            )
            pages = max(1, -(-total // PAGE_SIZE))
            page = min(max(page, 1), pages)
            records = uow.session.scalars(
                select(ChangeRecord)
                .where(condition)
                .order_by(
                    ChangeRecord.changed_at.desc(), ChangeRecord.id.desc()
                )
                .offset((page - 1) * PAGE_SIZE)
                .limit(PAGE_SIZE)
            ).all()
            names = self._names(uow.session, records)
            measures = rule_measure_names(uow.session)
            changes = []
            for record in records:
                old = (
                    json.loads(record.old_content)
                    if record.old_content
                    else None
                )
                new = json.loads(record.new_content)
                entity = record.entity_type
                changes.append(
                    ChangeView(
                        changed_at=record.changed_at,
                        user_name=names.get(record.user_id, "–"),
                        entity_label=ENTITY_LABELS[entity],
                        slug=ENTITY_SLUGS[entity],
                        entity_id=record.entity_id,
                        description=describe(entity, new, measures),
                        created=old is None,
                        fields=_fields(
                            entity, old, new, names, old is None, measures
                        ),
                    )
                )
            return HistoryPage(
                header=self._header(patient),
                changes=changes,
                page=page,
                pages=pages,
                total=total,
            )

    def entry_history(
        self, user_id: int, patient_id: int, slug: str, entity_id: int
    ) -> EntryHistory:
        """
        Open all versions of one entry (D06, US-18).

        input arguments:
        - user_id: doctor opening the history
        - patient_id: primary key of the patient
        - slug: kind of entry as address part, e.g. "diagnose"
        - entity_id: primary key of the entry
        dependencies:
        - _open, _header, _fields, rule_measure_names
        output arguments:
        All versions in chronological order; raises NotFoundError
        """
        entity = SLUGS.get(slug)
        if entity is None:
            raise NotFoundError()
        with self._database.unit_of_work(write=True) as uow:
            if entity == "patient":
                if entity_id != patient_id:
                    raise NotFoundError()
            else:
                self._entry(
                    uow.session, _MODELS[entity], patient_id, entity_id
                )
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_HISTORY
            )
            records = uow.session.scalars(
                select(ChangeRecord)
                .where(
                    ChangeRecord.entity_type == entity,
                    ChangeRecord.entity_id == entity_id,
                )
                .order_by(ChangeRecord.changed_at, ChangeRecord.id)
            ).all()
            if not records:
                raise NotFoundError()
            names = self._names(uow.session, records)
            measures = rule_measure_names(uow.session)
            versions, previous = [], None
            for number, record in enumerate(records, start=1):
                content = json.loads(record.new_content)
                fields = _fields(
                    entity, previous, content, names, True, measures
                )
                if previous is None:
                    fields = [
                        FieldValue(f.label, None, f.new, False) for f in fields
                    ]
                versions.append(
                    VersionView(
                        number=number,
                        changed_at=record.changed_at,
                        user_name=names.get(record.user_id, "–"),
                        created=record.old_content is None,
                        fields=fields,
                    )
                )
                previous = content
            return EntryHistory(
                header=self._header(patient),
                entity_label=ENTITY_LABELS[entity],
                description=describe(entity, previous, measures),
                versions=versions,
            )
