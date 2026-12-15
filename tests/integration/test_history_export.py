"""Tests of the change history (US-18, D06) and the export (US-20)."""

import json

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.persistence.models import (
    AccessLogEntry,
    Diagnosis,
    Patient,
)

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
    "phone": "0151 2345678",
}
DIABETES = {
    "icd10_code": "E11.9",
    "designation": "Diabetes mellitus Typ 2",
    "kind": "chronic",
    "diagnosed_on": "03.03.2019",
}


def new_record(web, services):
    """Create a patient as doctor and return address and key."""
    web.login("sabine.keller")
    web.post("/patienten/neu", ANNA)
    with services.database.unit_of_work() as uow:
        patient_id = uow.session.scalar(select(Patient.id))
    return f"/patienten/{patient_id}", patient_id


def diagnosis(services):
    """Return the stored diagnosis."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(select(Diagnosis)).one()


def page(web, url):
    """Return a page as text."""
    return web.client.get(url).get_data(as_text=True)


def corrected(web, services, url):
    """Create a diagnosis and correct its code once."""
    web.post(f"{url}/diagnosen/neu", DIABETES)
    stored = diagnosis(services)
    web.post(
        f"{url}/diagnosen/{stored.id}",
        {**DIABETES, "icd10_code": "E11.90", "version": str(stored.version)},
    )
    return stored.id


def test_versions_show_time_person_and_original(web, services):
    """All versions with time and person; the original stays (US-18)."""
    url, _ = new_record(web, services)
    entry_id = corrected(web, services, url)
    versions = page(web, f"{url}/historie/diagnose/{entry_id}")
    assert "Version 1" in versions
    assert "Version 2" in versions
    assert versions.count("Dr. Sabine Keller") >= 2
    assert "vorher: E11.9" in versions
    assert ">E11.90" in versions or "E11.90 <" in versions


def test_record_history_lists_all_changes(web, services):
    """The register lists creations and changes, newest first."""
    url, _ = new_record(web, services)
    corrected(web, services, url)
    history = page(web, f"{url}/historie")
    assert history.index("Geändert") < history.index(
        "Diagnose: E11.9 Diabetes"
    )
    assert "Stammdaten: Berger, Anna" in history
    assert "Angelegt" in history


def test_master_data_versions_are_reachable(web, services):
    """The master data have versions as well (GR-07)."""
    url, patient_id = new_record(web, services)
    versions = page(web, f"{url}/historie/stammdaten/{patient_id}")
    assert "Version 1" in versions
    assert "Versichertennummer" in versions


def test_history_is_for_doctors_only(web, services):
    """MFA and administration cannot read the history (table 7)."""
    url, patient_id = new_record(web, services)
    web.post("/abmelden")
    for username in ("laura.weber", "thomas.brandt"):
        web.login(username)
        assert web.client.get(f"{url}/historie").status_code == 403
        target = f"{url}/historie/stammdaten/{patient_id}"
        assert web.client.get(target).status_code == 403
        web.post("/abmelden")


def test_history_has_no_delete_function(app):
    """There is no route to change or delete the history (US-18 AK 3)."""
    for rule in app.url_map.iter_rules():
        if "historie" in rule.rule:
            assert rule.methods <= {"GET", "HEAD", "OPTIONS"}


def test_versions_of_foreign_entries_are_not_found(web, services):
    """Versions are only shown through the record of the entry."""
    url, _ = new_record(web, services)
    entry_id = corrected(web, services, url)
    web.post(
        "/patienten/neu",
        {**ANNA, "first_name": "Bernd", "insurance_number": "B123456789"},
    )
    with services.database.unit_of_work() as uow:
        other = uow.session.scalar(
            select(Patient.id).where(Patient.first_name == "Bernd")
        )
    target = f"/patienten/{other}/historie/diagnose/{entry_id}"
    assert web.client.get(target).status_code == 404
    assert web.client.get(f"{url}/historie/unbekannt/1").status_code == 404


def export(web, url):
    """Download the export of a record."""
    return web.post(f"{url}/export")


def test_export_is_json_in_utf8_with_filename(web, services):
    """JSON in UTF-8 named after record and day (US-20 AK 2)."""
    url, patient_id = new_record(web, services)
    response = export(web, url)
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    disposition = response.headers["Content-Disposition"]
    assert f"praxisrecall_export_{patient_id}_20261201.json" in disposition
    assert response.headers["Cache-Control"] == "no-store"
    content = json.loads(response.get_data().decode("utf-8"))
    assert content["formatversion"] == "1.3"
    assert content["erstelltVon"] == "sabine.keller"
    assert content["erstelltAm"].startswith("2026-12-01T")


def test_export_holds_master_data_and_all_entries(web, services):
    """Master data, all medical entries and appointments (US-20 AK 1)."""
    url, _ = new_record(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    web.post(
        f"{url}/allergien", {"trigger": "Penicillin", "reaction": "Exanthem"}
    )
    web.post(
        f"{url}/vitalwerte/neu",
        {
            "measured_on": "01.12.2026",
            "measured_time": "07:30",
            "height_cm": "168",
            "weight_kg": "81,5",
            "systolic": "138",
            "diastolic": "86",
        },
    )
    content = json.loads(export(web, url).get_data().decode("utf-8"))
    patient = content["patient"]
    assert patient["geburtsdatum"] == "1968-04-12"
    assert patient["geschlecht"] == "weiblich"
    assert patient["versicherung"]["versichertennummer"] == "A123456789"
    assert patient["kontakt"]["email"] is None
    assert content["diagnosen"][0]["icd10"] == "E11.9"
    assert content["diagnosen"][0]["abgeschlossenAm"] is None
    assert content["allergien"][0]["ausloeser"] == "Penicillin"
    vital = content["vitalwerte"][0]
    assert (vital["groesseCm"], vital["gewichtKg"], vital["bmi"]) == (
        168,
        81.5,
        28.9,
    )
    assert "T07:30:00" in vital["gemessenAm"]
    for key in (
        "medikation",
        "risikofaktoren",
        "familienanamnese",
        "impfungen",
        "vorsorgeuntersuchungen",
        "ablehnungen",
        "termine",
    ):
        assert content[key] == []


def test_every_export_is_protocolled(web, services):
    """Each export is written to the access protocol (US-20 AK 3)."""
    url, patient_id = new_record(web, services)
    export(web, url)
    export(web, url)
    with services.database.unit_of_work() as uow:
        exports = uow.session.scalars(
            select(AccessLogEntry).where(
                AccessLogEntry.action == AccessAction.RECORD_EXPORTED,
                AccessLogEntry.patient_id == patient_id,
            )
        ).all()
    assert len(exports) == 2


def test_export_is_for_doctors_only(web, services):
    """MFA and administration cannot export (table 7)."""
    url, _ = new_record(web, services)
    web.post("/abmelden")
    for username in ("laura.weber", "thomas.brandt"):
        web.login(username)
        assert export(web, url).status_code == 403
        web.post("/abmelden")


def test_export_button_and_history_tab_for_doctors(web, services):
    """Doctors see export and history; MFA see neither (D04)."""
    url, _ = new_record(web, services)
    overview = page(web, url)
    assert "Akte exportieren" in overview
    assert "Änderungshistorie" in overview
    web.post("/abmelden")
    web.login("laura.weber")
    overview = page(web, url)
    assert "Akte exportieren" not in overview
    assert "Änderungshistorie" not in overview


def test_export_without_csrf_token_is_rejected(web, services):
    """A foreign page cannot start an export (CSRF, AE-10)."""
    url, _ = new_record(web, services)
    response = web.client.post(f"{url}/export")
    assert response.status_code == 400
    assert response.mimetype == "text/html"
