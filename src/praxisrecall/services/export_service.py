"""
Export of a record as a file (US-20, specification chapter 5).

The file answers requests for access under Art. 15 GDPR. It is JSON in
UTF-8 (RFC 8259) with dates and points in time after RFC 3339; missing
values are written as null so that the structure stays the same.
Appointments are part of the export (US-20 AK 1). The
field names are German like the user interface. Change and access
protocols are not part of the export.
"""

import json
from dataclasses import dataclass
from datetime import date

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.risk_factors import RiskKind, since_start
from praxisrecall.persistence.models import Patient
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.record_base import RecordServiceBase
from praxisrecall.services.vitals_service import vital_views

#: Version of the export format (specification chapter 5); version 1.1
#: adds the refused measures (US-31, Ä-34), version 1.2 the risk
#: factors (US-24, Ä-37), version 1.3 the family history (US-25, Ä-38).
FORMAT_VERSION = "1.3"


@dataclass(frozen=True)
class ExportFile:
    """
    Content of an export ready for download.

    attributes:
    - filename: name "praxisrecall_export_<ID>_<JJJJMMTT>.json"
    - content: JSON text encoded in UTF-8
    """

    filename: str
    content: bytes


def _day(value: date | None) -> str | None:
    """
    Write a calendar day after RFC 3339 ("JJJJ-MM-TT").

    input arguments:
    - value: calendar day, or None
    dependencies:
    - none
    output arguments:
    Text, or None
    """
    return value.isoformat() if value is not None else None


def _moment(value) -> str | None:
    """
    Write a stored UTC point in time with German time zone offset.

    input arguments:
    - value: point in time in UTC without time zone, or None
    dependencies:
    - to_local
    output arguments:
    Text such as "2026-11-04T09:12:00+01:00", or None
    """
    if value is None:
        return None
    return to_local(value).isoformat(timespec="seconds")


def _number(value):
    """
    Write a measured value; whole numbers without decimals.

    input arguments:
    - value: number, or None
    dependencies:
    - none
    output arguments:
    int, float or None
    """
    if value is None:
        return None
    number = float(value)
    return int(number) if number == int(number) else number


def _name(account) -> str | None:
    """
    Name the person of the practice behind an entry.

    input arguments:
    - account: user account, or None
    dependencies:
    - none
    output arguments:
    Name, or None
    """
    return account.display_name if account is not None else None


def record_content(patient: Patient, exported_by: str, now) -> dict:
    """
    Compose the content of an export (specification chapter 5, Ä-13).

    input arguments:
    - patient: stored patient with all entries
    - exported_by: user name of the exporting person
    - now: point in time of the export (UTC)
    dependencies:
    - vital_views, since_start and the formatting helpers
    output arguments:
    Content with German field names (dict)
    """
    vitals = sorted(vital_views(patient), key=lambda view: view.measured_at)
    kinds = list(RiskKind)
    risks = sorted(
        patient.risk_factors,
        key=lambda entry: (
            kinds.index(entry.kind),
            entry.since is not None,
            since_start(entry.since) if entry.since else date.min,
        ),
    )
    return {
        "formatversion": FORMAT_VERSION,
        "erstelltAm": _moment(now),
        "erstelltVon": exported_by,
        "patient": {
            "id": patient.id,
            "vorname": patient.first_name,
            "nachname": patient.last_name,
            "geburtsdatum": _day(patient.birth_date),
            "geschlecht": patient.sex.label,
            "versicherung": {
                "art": patient.insurance_type.label,
                "versichertennummer": patient.insurance_number,
            },
            "kontakt": {
                "adresse": patient.address,
                "telefon": patient.phone,
                "email": patient.email,
                "notfallkontakt": patient.emergency_contact,
            },
            "einwilligungen": [
                {
                    "kanal": consent.channel.label,
                    "erteiltAm": _day(consent.granted_on),
                    "widerrufenAm": _day(consent.revoked_on),
                }
                for consent in patient.consents
            ],
        },
        "diagnosen": [
            {
                "icd10": entry.icd10_code,
                "bezeichnung": entry.designation,
                "art": entry.kind.label,
                "festgestelltAm": _day(entry.diagnosed_on),
                "abgeschlossenAm": _day(entry.closed_on),
            }
            for entry in patient.diagnoses
        ],
        "allergien": [
            {
                "ausloeser": entry.trigger,
                "reaktion": entry.reaction,
                "erfasstAm": _day(entry.recorded_on),
                "aufgehobenAm": _day(entry.lifted_on),
            }
            for entry in patient.allergies
        ],
        "medikation": [
            {
                "wirkstoff": entry.substance,
                "dosierung": entry.dosage,
                "einnahmeschema": entry.schedule,
                "startdatum": _day(entry.start_date),
                "enddatum": _day(entry.end_date),
                "verordnetVon": _name(entry.prescribed_by),
                "externeStelle": entry.external_source,
            }
            for entry in patient.medications
        ],
        "vitalwerte": [
            {
                "gemessenAm": _moment(view.measured_at),
                "groesseCm": _number(view.height_cm),
                "gewichtKg": _number(view.weight_kg),
                "bmi": _number(view.bmi),
                "blutdruckSys": view.systolic,
                "blutdruckDia": view.diastolic,
            }
            for view in vitals
        ],
        "risikofaktoren": [
            {
                "art": entry.kind.label,
                "menge": entry.amount,
                "einheit": entry.kind.unit,
                "seit": entry.since,
            }
            for entry in risks
        ],
        "familienanamnese": [
            {
                "verwandtschaft": entry.relative.label
                if entry.relative
                else None,
                "grad": entry.relative.degree if entry.relative else None,
                "erkrankung": entry.condition.label,
                "bezeichnung": entry.designation,
                "erkrankungsalter": entry.onset_age,
                "erfasstAm": _day(entry.recorded_on),
                "aufgehobenAm": _day(entry.lifted_on),
            }
            for entry in patient.family_history
        ],
        "impfungen": [
            {
                "massnahmeCode": entry.measure_code,
                "impfstoff": entry.vaccine,
                "chargennummer": entry.batch_number,
                "datum": _day(entry.performed_on),
                "impfverantwortlich": _name(entry.vaccinated_by),
                "externeStelle": entry.external_source,
            }
            for entry in patient.vaccinations
        ],
        "vorsorgeuntersuchungen": [
            {
                "massnahmeCode": entry.measure_code,
                "datum": _day(entry.performed_on),
                "ergebnis": entry.result,
            }
            for entry in patient.exams
        ],
        "ablehnungen": [
            {
                "massnahmeCode": entry.measure_code,
                "abgelehntAm": _day(entry.refused_on),
                "wiedervorlageAm": _day(entry.follow_up_on),
                "aufklaerung": entry.explanation,
                "aufgeklaertVon": _name(entry.informed_by),
                "zurueckgenommenAm": _day(entry.withdrawn_on),
            }
            for entry in patient.refusals
        ],
        "termine": [
            {
                "beginn": _moment(entry.starts_at),
                "dauerMinuten": entry.duration_minutes,
                "terminart": entry.kind.label,
                "status": entry.status.label,
                "behandelnd": entry.doctor.display_name,
            }
            for entry in patient.appointments
        ],
    }


class ExportService(RecordServiceBase):
    """Use case of the export of a record (US-20)."""

    def export(self, user_id: int, username: str, patient_id: int):
        """
        Export a record and record the export (US-20 AK 3).

        input arguments:
        - user_id: doctor exporting the record
        - username: user name of that doctor for the file
        - patient_id: primary key of the patient
        dependencies:
        - _patient, record_content, add_access_entry
        output arguments:
        File for download (ExportFile); raises NotFoundError
        """
        now = self._clock()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._patient(uow.session, patient_id)
            content = record_content(patient, username, now)
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.RECORD_EXPORTED,
                now,
                patient_id=patient.id,
            )
        day = to_local(now).strftime("%Y%m%d")
        return ExportFile(
            filename=f"praxisrecall_export_{patient_id}_{day}.json",
            content=json.dumps(content, ensure_ascii=False, indent=2).encode(
                "utf-8"
            ),
        )
