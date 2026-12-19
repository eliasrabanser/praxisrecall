"""Tests of the record registers (US-05 to US-08, D04, D05)."""

import json

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    Diagnosis,
    Medication,
    Patient,
    UserAccount,
)
from tests.integration.test_conflicts import comparison

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}
DIABETES = {
    "icd10_code": "E11.9",
    "designation": "Diabetes mellitus Typ 2",
    "kind": "chronic",
    "diagnosed_on": "03.03.2019",
}
CONFLICT = "zwischenzeitlich von einer anderen Person geändert"


def new_patient(web, services, data=None):
    """Create a patient as doctor and return the record address."""
    web.login("sabine.keller")
    web.post("/patienten/neu", data or ANNA)
    with services.database.unit_of_work() as uow:
        number = (data or ANNA)["insurance_number"]
        patient_id = uow.session.scalar(
            select(Patient.id).where(Patient.insurance_number == number)
        )
    return f"/patienten/{patient_id}", patient_id


def doctor_id(services):
    """Return the account of the test doctor."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount.id).where(
                UserAccount.username == "sabine.keller"
            )
        )


def medication(services, **changes):
    """Return form values of a medication by the test doctor."""
    return {
        "substance": "Metformin",
        "dosage": "1000 mg",
        "schedule": "1-0-1",
        "start_date": "01.03.2019",
        "end_date": "",
        "prescribed_by": str(doctor_id(services)),
        "external_source": "",
        **changes,
    }


def stored(services, model):
    """Return the stored entries of one kind in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(select(model).order_by(model.id)).all()


def changes(services, entity_type):
    """Return the change records of one kind in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(ChangeRecord)
            .where(ChangeRecord.entity_type == entity_type)
            .order_by(ChangeRecord.id)
        ).all()


def actions(services, patient_id):
    """Return the recorded actions for a record in order."""
    with services.database.unit_of_work() as uow:
        return list(
            uow.session.scalars(
                select(AccessLogEntry.action)
                .where(AccessLogEntry.patient_id == patient_id)
                .order_by(AccessLogEntry.id)
            )
        )


def page(web, url):
    """Return a page as text."""
    return web.client.get(url).get_data(as_text=True)


def test_overview_shows_allergies_diagnoses_and_medication(web, services):
    """The overview shows the current record (US-05 AK 1)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    web.post(
        f"{url}/allergien", {"trigger": "Penicillin", "reaction": "Exanthem"}
    )
    web.post(f"{url}/medikation/neu", medication(services))
    overview = page(web, url)
    assert (
        '<strong class="allergy-trigger">Penicillin</strong> '
        '<span class="allergy-reaction">– Exanthem</span>'
    ) in overview
    assert "E11.9" in overview
    assert "chronisch · seit 03/2019" in overview
    assert "Metformin" in overview


def test_every_register_records_the_access(web, services):
    """Each opening names the register in the protocol (US-05, Ä-14)."""
    url, patient_id = new_patient(web, services)
    before = len(actions(services, patient_id))
    registers = {
        "": AccessAction.VIEWED_OVERVIEW,
        "/diagnosen": AccessAction.VIEWED_DIAGNOSES,
        "/medikation": AccessAction.VIEWED_MEDICATION,
        "/allergien": AccessAction.VIEWED_ALLERGIES,
        "/vitalwerte": AccessAction.VIEWED_VITALS,
        "/impfungen": AccessAction.VIEWED_VACCINATIONS,
        "/vorsorge": AccessAction.VIEWED_EXAMS,
        "/stammdaten": AccessAction.VIEWED_MASTER_DATA,
        "/historie": AccessAction.VIEWED_HISTORY,
        "/diagnosen/neu": AccessAction.VIEWED_DIAGNOSES,
    }
    for register in registers:
        assert web.client.get(url + register).status_code == 200
    assert actions(services, patient_id)[before:] == list(registers.values())


def test_protocol_names_the_opened_register(web, services):
    """The administration sees which register was opened (Ä-14)."""
    url, _ = new_patient(web, services)
    web.client.get(url)
    web.client.get(f"{url}/medikation")
    web.post("/abmelden")
    web.login("thomas.brandt")
    page = web.client.get("/verwaltung/zugriffsprotokoll").get_data(
        as_text=True
    )
    assert "Akte geöffnet: Medikation" in page
    assert "Akte geöffnet: Übersicht" in page


def test_medical_assistant_reads_but_cannot_write(web, services):
    """MFA see the registers, medical entries are read-only (US-05 AK 3)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    web.post("/abmelden")
    web.login("laura.weber")
    register = page(web, f"{url}/diagnosen")
    assert "Diabetes mellitus Typ 2" in register
    assert "Diagnose hinzufügen" not in register
    overview = page(web, url)
    assert f'href="{url}/vitalwerte/neu"' in overview
    assert f'href="{url}/diagnosen/neu"' not in overview
    for target in ("/diagnosen/neu", "/medikation/neu"):
        assert web.client.get(url + target).status_code == 403
    assert web.post(f"{url}/diagnosen/neu", DIABETES).status_code == 403
    assert (
        web.post(f"{url}/allergien", {"trigger": "Latex"}).status_code == 403
    )


def test_administration_cannot_open_registers(web, services):
    """The administration has no access to medical content (table 7)."""
    url, _ = new_patient(web, services)
    web.post("/abmelden")
    web.login("thomas.brandt")
    for register in ("", "/diagnosen", "/medikation", "/allergien"):
        assert web.client.get(url + register).status_code == 403


def test_invalid_icd10_code_is_reported(web, services):
    """The ICD-10 code is checked for a valid format (US-06 AK 1)."""
    url, _ = new_patient(web, services)
    response = web.post(
        f"{url}/diagnosen/neu", {**DIABETES, "icd10_code": "E1"}
    )
    assert "Format: z. B. E11 oder E11.9." in response.get_data(as_text=True)
    assert stored(services, Diagnosis) == []


def test_diagnosis_is_closed_instead_of_deleted(web, services):
    """Diagnoses are closed with a date, never deleted (US-06, GR-09)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    diagnosis = stored(services, Diagnosis)[0]
    close = f"{url}/diagnosen/{diagnosis.id}/abschliessen"
    form = {"version": str(diagnosis.version)}
    early = web.post(close, {**form, "datum": "01.01.2019"})
    assert "nicht vor dem Feststellungsdatum" in early.get_data(as_text=True)
    assert web.post(close, {**form, "datum": "15.11.2026"}).status_code == 302
    register = page(web, f"{url}/diagnosen")
    assert "Abgeschlossene Diagnosen" in register
    assert "03.03.2019 – 15.11.2026" in register
    overview = page(web, url)
    assert "Keine offenen Diagnosen." in overview
    assert "1 abgeschlossene Diagnose</a>" in overview
    assert f"{url}/diagnosen#abgeschlossen" in overview
    assert len(stored(services, Diagnosis)) == 1
    assert [r.old_content is None for r in changes(services, "diagnosis")] == [
        True,
        False,
    ]


def test_diagnosis_correction_is_recorded_and_versioned(web, services):
    """Corrections create change records and need the version (GR-08)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    opened = stored(services, Diagnosis)[0]
    edit = f"{url}/diagnosen/{opened.id}"
    form = {**DIABETES, "version": str(opened.version)}
    assert web.post(edit, {**form, "icd10_code": "E11.90"}).status_code == 302
    record = changes(services, "diagnosis")[-1]
    assert json.loads(record.old_content)["icd10_code"] == "E11.9"
    assert json.loads(record.new_content)["icd10_code"] == "E11.90"
    stale = web.post(edit, {**form, "icd10_code": "E11.91"})
    assert CONFLICT in stale.get_data(as_text=True)
    assert comparison(stale) == [("ICD-10-Code", "E11.90", "E11.91")]
    assert 'value="E11.90"' in stale.get_data(as_text=True)
    assert stored(services, Diagnosis)[0].icd10_code == "E11.90"


def test_allergy_header_shows_not_recorded_and_none_known(web, services):
    """The header separates "nicht erfasst" and "keine bekannt" (GR-13)."""
    url, _ = new_patient(web, services)
    assert "nicht erfasst" in page(web, url)
    web.post(f"{url}/allergien/keine-bekannt")
    assert "keine bekannt" in page(web, url)
    web.post(f"{url}/allergien", {"trigger": "Latex", "reaction": ""})
    overview = page(web, url)
    assert "Latex" in overview
    assert "keine bekannt" not in overview.split("allergy-items")[1][:200]


def test_none_known_is_lifted_by_a_new_allergy(web, services):
    """Recording an allergy lifts "keine bekannt" (GR-34)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/allergien/keine-bekannt")
    web.post(f"{url}/allergien", {"trigger": "Latex", "reaction": ""})
    register = page(web, f"{url}/allergien")
    assert "Aufgehobene Einträge" in register
    assert "„Keine bekannt“ dokumentieren" not in register
    rejected = web.post(f"{url}/allergien/keine-bekannt")
    assert rejected.status_code == 302


def test_lifted_allergy_leaves_the_header(web, services):
    """Lifted allergies no longer appear in the header (US-07 AK 3)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/allergien", {"trigger": "Latex", "reaction": ""})
    register = page(web, f"{url}/allergien")
    entry_id = register.split("/allergien/")[1].split("/aufheben")[0]
    version = stored_version(services, entry_id)
    response = web.post(
        f"{url}/allergien/{entry_id}/aufheben",
        {"datum": "01.12.2026", "version": version},
    )
    assert response.status_code == 302
    assert "nicht erfasst" in page(web, url)
    assert "Latex" in page(web, f"{url}/allergien")


def stored_version(services, entry_id):
    """Return the version of an allergy as text."""
    from praxisrecall.persistence.models import Allergy

    with services.database.unit_of_work() as uow:
        return str(uow.session.get(Allergy, int(entry_id)).version)


def test_medication_is_discontinued_instead_of_deleted(web, services):
    """Discontinuing sets today as end date (US-08 AK 2, 3, GR-10)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/medikation/neu", medication(services))
    entry = stored(services, Medication)[0]
    web.post(
        f"{url}/medikation/{entry.id}/absetzen",
        {"version": str(entry.version)},
    )
    register = page(web, f"{url}/medikation")
    assert "Abgesetzte Medikation" in register
    assert "01.03.2019 – 01.12.2026" in register
    overview = page(web, url)
    assert "1 abgesetztes Medikament</a>" in overview
    assert f"{url}/medikation#abgesetzt" in overview


def test_external_prescription_names_the_place(web, services):
    """Prescriptions outside the practice name the place (US-08, GR-32)."""
    url, _ = new_patient(web, services)
    missing = web.post(
        f"{url}/medikation/neu", medication(services, prescribed_by="")
    )
    assert "Bitte die externe Stelle angeben" in missing.get_data(as_text=True)
    web.post(
        f"{url}/medikation/neu",
        medication(
            services, prescribed_by="", external_source="Klinik am See"
        ),
    )
    assert "extern: Klinik am See" in page(web, f"{url}/medikation")


def test_outdated_medication_form_shows_both_states(web, services):
    """Selections appear with their labels in the comparison (GR-08)."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/medikation/neu", medication(services))
    opened = stored(services, Medication)[0]
    edit = f"{url}/medikation/{opened.id}"
    form = {**medication(services), "version": str(opened.version)}
    assert web.post(edit, {**form, "dosage": "500 mg"}).status_code == 302
    stale = web.post(
        edit, {**form, "prescribed_by": "", "external_source": "Klinik am See"}
    )
    assert CONFLICT in stale.get_data(as_text=True)
    assert comparison(stale) == [
        ("Dosierung", "500 mg", "1000 mg"),
        ("Verordnet von", "Dr. Sabine Keller", "–"),
        ("Externe Stelle", "–", "Klinik am See"),
    ]
    assert "data-unsaved-warning data-unsaved>" in stale.get_data(as_text=True)
    current = stored(services, Medication)[0]
    assert (current.dosage, current.external_source) == ("500 mg", None)


def test_medication_dates_are_checked(web, services):
    """Start not in the future, end not before start (US-08 AK 4)."""
    url, _ = new_patient(web, services)
    for dates in (
        {"start_date": "02.12.2026"},
        {"start_date": "01.11.2026", "end_date": "31.10.2026"},
    ):
        response = web.post(
            f"{url}/medikation/neu", medication(services, **dates)
        )
        assert "Das Startdatum darf nicht in der Zukunft" in response.get_data(
            as_text=True
        )
    assert stored(services, Medication) == []


def test_entries_of_another_record_are_not_found(web, services):
    """An entry can only be changed through its own record."""
    url, _ = new_patient(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    other, _ = new_patient(
        web,
        services,
        {**ANNA, "first_name": "Bernd", "insurance_number": "B123456789"},
    )
    diagnosis = stored(services, Diagnosis)[0]
    assert (
        web.client.get(f"{other}/diagnosen/{diagnosis.id}").status_code == 404
    )


def test_changes_are_protocolled(web, services):
    """Creating and changing entries are protocolled (NFA-03)."""
    url, patient_id = new_patient(web, services)
    web.post(f"{url}/medikation/neu", medication(services))
    entry = stored(services, Medication)[0]
    web.post(
        f"{url}/medikation/{entry.id}/absetzen",
        {"version": str(entry.version)},
    )
    recorded = actions(services, patient_id)
    assert AccessAction.ENTRY_CREATED in recorded
    assert AccessAction.ENTRY_UPDATED in recorded
