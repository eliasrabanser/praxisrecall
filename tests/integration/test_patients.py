"""Tests of the patient dialogs (US-02 to US-04, D03, D04, D05, D10)."""

import json
import time
from datetime import date, datetime

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.patients import InsuranceType, Sex, search_key
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    Patient,
)
from tests.integration.test_conflicts import comparison

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
    "phone": "0151 2345678",
    "email": "",
    "address": "",
    "emergency_contact": "",
}
JUERGEN = {
    **ANNA,
    "first_name": "Jürgen",
    "last_name": "Müller",
    "birth_date": "03.05.1950",
    "sex": "male",
    "insurance_number": "M123456789",
}
CONFLICT = "zwischenzeitlich von einer anderen Person geändert"


def create(web, data=None, **changes):
    """Send the form of dialog D10."""
    return web.post("/patienten/neu", {**(data or ANNA), **changes})


def stored(services, number="A123456789"):
    """Load a stored patient by insurance number."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(Patient).where(Patient.insurance_number == number)
        )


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


def changes(services, entity_type):
    """Return the change records of one kind in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(ChangeRecord)
            .where(ChangeRecord.entity_type == entity_type)
            .order_by(ChangeRecord.id)
        ).all()


def table(response):
    """Return the table body of a page."""
    page = response.get_data(as_text=True)
    return page.split("<tbody>")[1].split("</tbody>")[0]


def find(web, term):
    """Search patients in dialog D03."""
    return web.client.get("/patienten/", query_string={"q": term})


def test_new_patient_opens_record_with_computed_age(web, services):
    """A new patient is stored, the age is computed (US-02 AK 1, 2)."""
    web.login("laura.weber")
    response = create(web)
    patient = stored(services)
    assert response.headers["Location"].endswith(f"/patienten/{patient.id}")
    page = web.client.get(f"/patienten/{patient.id}").get_data(as_text=True)
    assert "Berger, Anna" in page
    assert "58 Jahre" in page
    record = changes(services, "patient")[0]
    assert record.old_content is None
    assert json.loads(record.new_content)["insurance_number"] == "A123456789"
    assert actions(services, patient.id) == [
        AccessAction.PATIENT_CREATED,
        AccessAction.VIEWED_OVERVIEW,
    ]


def test_invalid_master_data_are_reported_per_field(web):
    """Invalid inputs are reported below the fields (US-02 AK 4)."""
    web.login("sabine.keller")
    page = create(
        web,
        first_name="R2D2",
        birth_date="31.02.1968",
        insurance_number="123",
        email="kein-at",
    ).get_data(as_text=True)
    assert "Bitte einen gültigen Namen eingeben." in page
    assert "Bitte ein gültiges Geburtsdatum eingeben." in page
    assert 'id="insurance_number-fehler"' in page
    assert "Bitte eine gültige E-Mail-Adresse eingeben." in page


def test_insurance_numbers_are_unique(web):
    """An insurance number is used only once (GR-05)."""
    web.login("laura.weber")
    create(web)
    page = create(web, first_name="Bernd", last_name="Huber")
    assert "Diese Versichertennummer ist bereits vergeben." in page.get_data(
        as_text=True
    )


def test_duplicate_hint_can_be_confirmed(web, services):
    """Same name and birth date need a confirmation (GR-04, US-02 AK 3)."""
    web.login("laura.weber")
    create(web)
    twin = {"first_name": "anna", "last_name": "BERGER"}
    page = create(web, insurance_number="B987654321", **twin)
    assert "Möglicherweise ist diese Person bereits erfasst." in (
        page.get_data(as_text=True)
    )
    assert stored(services, "B987654321") is None
    response = create(
        web, insurance_number="B987654321", dublette_bestaetigt="1", **twin
    )
    assert response.status_code == 302
    assert stored(services, "B987654321") is not None


def test_master_data_change_is_recorded(web, services):
    """Every change creates a change record (US-03 AK 1, GR-07)."""
    web.login("laura.weber")
    create(web)
    patient = stored(services)
    response = web.post(
        f"/patienten/{patient.id}/stammdaten/bearbeiten",
        {**ANNA, "phone": "0151 9999999", "version": str(patient.version)},
    )
    assert response.status_code == 302
    record = changes(services, "patient")[-1]
    assert json.loads(record.old_content)["phone"] == "0151 2345678"
    assert json.loads(record.new_content)["phone"] == "0151 9999999"
    assert AccessAction.PATIENT_UPDATED in actions(services, patient.id)


def test_outdated_master_data_form_is_rejected(web, services):
    """A form opened before another change is not saved (GR-08)."""
    web.login("laura.weber")
    create(web)
    opened = stored(services)
    url = f"/patienten/{opened.id}/stammdaten/bearbeiten"
    form = {**ANNA, "version": str(opened.version)}
    web.post(url, {**form, "phone": "0151 1111111"})
    page = web.post(url, {**form, "phone": "0151 2222222"})
    assert CONFLICT in page.get_data(as_text=True)
    assert comparison(page) == [("Telefon", "0151 1111111", "0151 2222222")]
    assert stored(services).phone == "0151 1111111"


def test_consents_are_recorded_per_channel_with_date(web, services):
    """Consents are recorded per channel with date (US-03 AK 2)."""
    web.login("laura.weber")
    create(web)
    patient = stored(services)
    url = f"/patienten/{patient.id}/einwilligungen"
    web.post(
        url, {"kanal": "email", "aktion": "erteilen", "datum": "15.11.2026"}
    )
    master_data = f"/patienten/{patient.id}/stammdaten"
    page = web.client.get(master_data).get_data(as_text=True)
    assert "Erteilt am 15.11.2026" in page
    assert "Keine Einwilligung" in page
    web.post(
        url, {"kanal": "email", "aktion": "widerrufen", "datum": "01.12.2026"}
    )
    page = web.client.get(master_data).get_data(as_text=True)
    assert "Widerrufen am 01.12.2026" in page
    grant, revocation = changes(services, "consent")
    assert grant.old_content is None
    assert json.loads(revocation.new_content)["revoked_on"] == "2026-12-01"


def test_revocation_before_consent_is_rejected(web, services):
    """A revocation cannot lie before the consent."""
    web.login("laura.weber")
    create(web)
    patient = stored(services)
    url = f"/patienten/{patient.id}/einwilligungen"
    web.post(
        url, {"kanal": "sms", "aktion": "erteilen", "datum": "15.11.2026"}
    )
    page = web.post(
        url, {"kanal": "sms", "aktion": "widerrufen", "datum": "01.11.2026"}
    ).get_data(as_text=True)
    assert "Der Widerruf darf nicht vor der Einwilligung liegen." in page


def test_search_by_partial_name_ignores_case_and_umlauts(web):
    """Names are found by part, case and umlauts do not matter (US-04)."""
    web.login("laura.weber")
    create(web)
    create(web, JUERGEN)
    for term in ("müll", "MÜLLER", "jürgen müller", "Müller Jürgen"):
        rows = table(find(web, term))
        assert "Müller, Jürgen" in rows
        assert "Berger" not in rows


def test_search_by_birth_date_and_insurance_number(web):
    """Date of birth and insurance number find the record (US-04)."""
    web.login("laura.weber")
    create(web)
    create(web, JUERGEN)
    for term in ("12.04.1968", "a123456789"):
        rows = table(find(web, term))
        assert "Berger, Anna" in rows
        assert "Müller" not in rows


def test_hit_list_shows_name_birth_date_and_age(web):
    """The hit list shows name, date of birth and age (US-04 AK 2)."""
    web.login("sabine.keller")
    create(web)
    rows = table(find(web, "berger"))
    for text in ("Berger, Anna", "12.04.1968", "58 Jahre"):
        assert text in rows


def test_search_answers_within_a_second_for_1000_patients(web, services):
    """Hits appear within one second for 1,000 records (US-04 AK 3)."""
    with services.database.unit_of_work(write=True) as uow:
        uow.session.add_all(
            Patient(
                first_name="Testperson",
                last_name=f"Nachname{number}",
                birth_date=date(1950, 1, 1),
                sex=Sex.DIVERSE,
                insurance_type=InsuranceType.STATUTORY,
                insurance_number=f"T{number:09d}",
                search_name=search_key(f"Nachname{number} Testperson"),
                created_at=datetime(2026, 1, 1),
            )
            for number in range(1000)
        )
    web.login("laura.weber")
    started = time.perf_counter()
    response = find(web, "nachname99")
    assert time.perf_counter() - started < 1.0
    assert "Nachname999, Testperson" in table(response)


def test_administration_cannot_open_patient_pages(web, services):
    """The administration has no access to patient data (US-17 AK 3)."""
    web.login("laura.weber")
    create(web)
    patient_id = stored(services).id
    web.post("/abmelden")
    web.login("thomas.brandt")
    for url in (
        "/patienten/",
        "/patienten/neu",
        f"/patienten/{patient_id}",
        f"/patienten/{patient_id}/stammdaten",
        f"/patienten/{patient_id}/stammdaten/bearbeiten",
    ):
        assert web.client.get(url).status_code == 403


def test_access_protocol_names_the_record(web):
    """The protocol shows the affected record (US-19 AK 1)."""
    web.login("laura.weber")
    response = create(web)
    web.client.get(response.headers["Location"])
    web.post("/abmelden")
    web.login("thomas.brandt")
    rows = table(web.client.get("/verwaltung/zugriffsprotokoll"))
    assert "Berger, Anna (geb. 12.04.1968)" in rows
    assert "Patient:in angelegt" in rows
    assert "Akte geöffnet: Übersicht" in rows


def test_start_page_offers_quick_search(web):
    """The start page of medical roles has a quick search (D02)."""
    web.login("sabine.keller")
    page = web.client.get("/").get_data(as_text=True)
    assert "Schnellsuche" in page
    assert 'action="/patienten/"' in page


def test_unknown_patient_is_not_found(web):
    """Unknown records lead to the German error page."""
    web.login("sabine.keller")
    assert web.client.get("/patienten/9999").status_code == 404


def add_patients(services, count, last_name="Nachname"):
    """Store many patients directly, numbered for a stable order."""
    with services.database.unit_of_work(write=True) as uow:
        uow.session.add_all(
            Patient(
                first_name="Testperson",
                last_name=f"{last_name}{number:03d}",
                birth_date=date(1950, 1, 1),
                sex=Sex.DIVERSE,
                insurance_type=InsuranceType.STATUTORY,
                insurance_number=f"N{number:09d}",
                search_name=search_key(f"{last_name}{number:03d} Testperson"),
                created_at=datetime(2026, 1, 1),
            )
            for number in range(count)
        )


def names_in(response):
    """Return the names in the table of the list in order."""
    rows = table(response).split("</tr>")
    return [
        row.split('">')[1].split("</a>")[0] for row in rows if "<a " in row
    ]


def test_list_shows_all_patients_alphabetically(web):
    """Without a term the list shows everybody by last name (Ä-12)."""
    web.login("laura.weber")
    for first, last, number in (
        ("Zoe", "Zander", "Z123456789"),
        ("Ömer", "Öztürk", "O123456789"),
        ("Olga", "Ostermann", "P123456789"),
        ("Jürgen", "Müller", "M123456789"),
    ):
        create(web, first_name=first, last_name=last, insurance_number=number)
    response = web.client.get("/patienten/")
    assert names_in(response) == [
        "Müller, Jürgen",
        "Öztürk, Ömer",
        "Ostermann, Olga",
        "Zander, Zoe",
    ]
    assert "Alle Patient:innen" in response.get_data(as_text=True)


def test_list_is_split_into_pages_of_50(web, services):
    """At most 50 entries per page; further pages follow (Ä-12)."""
    add_patients(services, 120)
    web.login("laura.weber")
    first = web.client.get("/patienten/")
    page = first.get_data(as_text=True)
    assert len(names_in(first)) == 50
    assert "Seite 1 von 3 · Einträge 1–50 von 120" in page
    assert "seite=2" in page
    second = web.client.get("/patienten/", query_string={"seite": 2})
    assert names_in(second)[0] == "Nachname050, Testperson"
    last = web.client.get("/patienten/", query_string={"seite": 9})
    assert len(names_in(last)) == 20
    assert "Seite 3 von 3" in last.get_data(as_text=True)


def test_hits_are_paged_and_keep_the_term(web, services):
    """Search results use the same pages and keep the term (Ä-12)."""
    add_patients(services, 60, "Huber")
    add_patients_other = {"first_name": "Anna", "last_name": "Berger"}
    web.login("laura.weber")
    create(web, **add_patients_other)
    response = web.client.get("/patienten/", query_string={"q": "huber"})
    page = response.get_data(as_text=True)
    assert "Treffer für „huber“" in page
    assert "Einträge 1–50 von 60" in page
    assert "q=huber" in page
    assert "Berger" not in table(response)


def test_empty_list_has_a_hint(web):
    """An empty practice shows a hint instead of a table row."""
    web.login("laura.weber")
    page = web.client.get("/patienten/").get_data(as_text=True)
    assert "Noch keine Patient:innen erfasst." in page
