"""Tests of the registers of vital signs, vaccinations and examinations."""

import json

from sqlalchemy import select

from praxisrecall.persistence.models import (
    ChangeRecord,
    Patient,
    PerformedMeasure,
    UserAccount,
    Vaccination,
    VitalSign,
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
VITALS = {
    "measured_on": "01.12.2026",
    "measured_time": "07:30",
    "height_cm": "168",
    "weight_kg": "81,5",
    "systolic": "138",
    "diastolic": "86",
}
CONFLICT = "zwischenzeitlich von einer anderen Person geändert"


def new_record(web, services, username="laura.weber"):
    """Create a patient and return the record address."""
    web.login(username)
    web.post("/patienten/neu", ANNA)
    with services.database.unit_of_work() as uow:
        patient_id = uow.session.scalar(select(Patient.id))
    return f"/patienten/{patient_id}"


def account_id(services, username):
    """Return the primary key of an account."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount.id).where(UserAccount.username == username)
        )


def page(web, url):
    """Return a page as text."""
    return web.client.get(url).get_data(as_text=True)


def stored(services, model):
    """Return the stored entries of one kind in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(select(model).order_by(model.id)).all()


def vaccination(services, **changes):
    """Return form values of a vaccination the doctor is responsible for."""
    return {
        "measure_code": "IMPF_TETANUS",
        "vaccine": "Td-Impfstoff",
        "performed_on": "12.03.2025",
        "batch_number": "AB1234",
        "vaccinated_by": str(account_id(services, "sabine.keller")),
        "external_source": "",
        **changes,
    }


def test_mfa_records_vitals_with_bmi_and_marks(web, services):
    """Values, BMI and marks with symbol and text (US-09 AK 1, 2, 4)."""
    url = new_record(web, services)
    assert web.post(f"{url}/vitalwerte/neu", VITALS).status_code == 302
    register = page(web, f"{url}/vitalwerte")
    for text in (
        "168 cm",
        "81,5 kg",
        "28,9",
        "Übergewicht",
        "138/86",
        "Hochnormal",
    ):
        assert text in register
    assert 'class="mark-icon"' in register


def test_bmi_uses_the_latest_earlier_height(web, services):
    """A later weight uses the last recorded height (GR-11)."""
    url = new_record(web, services)
    web.post(f"{url}/vitalwerte/neu", VITALS)
    later = {
        **VITALS,
        "measured_time": "07:45",
        "height_cm": "",
        "weight_kg": "70",
    }
    web.post(f"{url}/vitalwerte/neu", later)
    register = page(web, f"{url}/vitalwerte")
    assert "24,8" in register


def test_overview_shows_the_latest_value_of_every_vital_sign(web, services):
    """Every value comes from its latest measurement (US-05, Ä-15)."""
    url = new_record(web, services)
    earlier = {**VITALS, "measured_on": "15.08.2026", "measured_time": "08:10"}
    web.post(f"{url}/vitalwerte/neu", earlier)
    later = {
        **VITALS,
        "measured_time": "07:30",
        "height_cm": "",
        "weight_kg": "70",
        "systolic": "",
        "diastolic": "",
    }
    web.post(f"{url}/vitalwerte/neu", later)
    overview = page(web, url)
    card = overview.split('id="titel-vitalwerte"')[1].split("</section>")[0]
    assert "168 cm" in card
    assert "gemessen am 15.08.2026" in card
    assert "70 kg" in card
    assert "gemessen am 01.12.2026" in card
    assert "24,8" in card
    assert "138/86" in card
    assert "Hochnormal" in card


def test_implausible_vitals_are_rejected(web, services):
    """Plausibility limits prevent obvious errors (US-09 AK 3)."""
    url = new_record(web, services)
    response = web.post(
        f"{url}/vitalwerte/neu", {**VITALS, "height_cm": "1680"}
    )
    assert "Bitte einen Wert zwischen 40 und 250 eingeben." in (
        response.get_data(as_text=True)
    )
    assert stored(services, VitalSign) == []


def test_vitals_correction_is_versioned(web, services):
    """Corrections create change records and need the version (GR-08)."""
    url = new_record(web, services)
    web.post(f"{url}/vitalwerte/neu", VITALS)
    entry = stored(services, VitalSign)[0]
    edit = f"{url}/vitalwerte/{entry.id}"
    form = {**VITALS, "version": str(entry.version)}
    assert web.post(edit, {**form, "weight_kg": "80"}).status_code == 302
    with services.database.unit_of_work() as uow:
        record = uow.session.scalars(
            select(ChangeRecord)
            .where(ChangeRecord.entity_type == "vital_sign")
            .order_by(ChangeRecord.id)
        ).all()[-1]
    assert json.loads(record.old_content)["weight_kg"] == 81.5
    stale = web.post(edit, {**form, "weight_kg": "79"})
    assert CONFLICT in stale.get_data(as_text=True)
    assert comparison(stale) == [("Gewicht in kg", "80", "79")]


def test_mfa_documents_a_practice_vaccination(web, services):
    """MFA document; a doctor is responsible (US-10 AK 1, AE-24)."""
    url = new_record(web, services)
    response = web.post(f"{url}/impfungen/neu", vaccination(services))
    assert response.status_code == 302
    register = page(web, f"{url}/impfungen")
    for text in (
        "Tetanus-Auffrischimpfung",
        "Td-Impfstoff",
        "AB1234",
        "Impfverantwortlich",
        "Dr. Sabine Keller",
    ):
        assert text in register


def test_only_doctors_can_be_responsible(web, services):
    """The form offers doctors only; an MFA is rejected (AE-24)."""
    url = new_record(web, services)
    form = page(web, f"{url}/impfungen/neu")
    assert "Impfverantwortliche Ärzt:in" in form
    assert ">Dr. Sabine Keller</option>" in form
    assert ">Laura Weber</option>" not in form
    rejected = web.post(
        f"{url}/impfungen/neu",
        vaccination(
            services, vaccinated_by=str(account_id(services, "laura.weber"))
        ),
    )
    assert "Bitte die externe Stelle angeben" in rejected.get_data(
        as_text=True
    )
    assert stored(services, PerformedMeasure) == []


def test_doctor_is_preselected_only_for_doctors(web, services):
    """Doctors are preselected, MFA choose the doctor themselves."""
    url = new_record(web, services)
    keller = account_id(services, "sabine.keller")
    selected = f'<option value="{keller}" selected>'
    assert selected not in page(web, f"{url}/impfungen/neu")
    web.post("/abmelden")
    web.login("sabine.keller")
    assert selected in page(web, f"{url}/impfungen/neu")


def test_external_vaccination_from_the_vaccination_card(web, services):
    """External place instead of person, batch optional (US-10 AK 4)."""
    url = new_record(web, services)
    web.post(
        f"{url}/impfungen/neu",
        vaccination(
            services,
            vaccinated_by="",
            batch_number="",
            external_source="Impfpass, Praxis Dr. Huber",
        ),
    )
    assert "extern: Impfpass, Praxis Dr. Huber" in page(
        web, f"{url}/impfungen"
    )


def test_vaccination_in_the_future_is_rejected(web, services):
    """The day of a vaccination is not in the future (US-10 AK 2)."""
    url = new_record(web, services)
    response = web.post(
        f"{url}/impfungen/neu",
        vaccination(services, performed_on="02.12.2026"),
    )
    assert "Das Datum darf nicht in der Zukunft liegen." in (
        response.get_data(as_text=True)
    )
    assert stored(services, PerformedMeasure) == []


def test_doctor_documents_an_examination(web, services):
    """Kind, date and result are recorded (US-11 AK 1)."""
    url = new_record(web, services, "sabine.keller")
    response = web.post(
        f"{url}/vorsorge/neu",
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "02.12.2023",
            "result": "unauffällig",
        },
    )
    assert response.status_code == 302
    register = page(web, f"{url}/vorsorge")
    assert "Gesundheitsuntersuchung" in register
    assert "unauffällig" in register


def test_examinations_are_read_only_for_mfa(web, services):
    """MFA read examinations but cannot document them (US-05 AK 3)."""
    url = new_record(web, services)
    assert web.client.get(f"{url}/vorsorge").status_code == 200
    assert web.client.get(f"{url}/vorsorge/neu").status_code == 403
    assert "Untersuchung dokumentieren" not in page(web, f"{url}/vorsorge")


def test_measures_share_one_table(web, services):
    """Vaccinations and examinations are performed measures (AE-21)."""
    url = new_record(web, services, "sabine.keller")
    web.post(
        f"{url}/impfungen/neu",
        vaccination(
            services, vaccinated_by=str(account_id(services, "sabine.keller"))
        ),
    )
    web.post(
        f"{url}/vorsorge/neu",
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "02.12.2023",
            "result": "unauffällig",
        },
    )
    kinds = [measure.kind for measure in stored(services, PerformedMeasure)]
    assert kinds == ["vaccination", "exam"]


def test_administration_cannot_open_the_registers(web, services):
    """The administration has no access to medical content (table 7)."""
    url = new_record(web, services)
    web.post("/abmelden")
    web.login("thomas.brandt")
    for register in ("/vitalwerte", "/impfungen", "/vorsorge"):
        assert web.client.get(url + register).status_code == 403


def test_examination_result_is_a_multi_line_text(web, services):
    """The result is a long, multi-line text (Ä-11)."""
    url = new_record(web, services, "sabine.keller")
    form = page(web, f"{url}/vorsorge/neu")
    assert '<textarea id="result" name="result"' in form
    result = "Allgemeinzustand gut.\r\nLabor ohne Befund.\r\n" + "x" * 1900
    response = web.post(
        f"{url}/vorsorge/neu",
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "01.12.2026",
            "result": result,
        },
    )
    assert response.status_code == 302
    register = page(web, f"{url}/vorsorge")
    assert (
        'class="cell-text">Allgemeinzustand gut.\nLabor ohne Befund.'
        in register
    )


def test_outdated_vaccination_form_shows_both_states(web, services):
    """The comparison names the responsible doctor (GR-08, AE-24)."""
    url = new_record(web, services)
    web.post(f"{url}/impfungen/neu", vaccination(services))
    opened = stored(services, PerformedMeasure)[0]
    edit = f"{url}/impfungen/{opened.id}"
    form = {**vaccination(services), "version": str(opened.version)}
    assert web.post(edit, {**form, "batch_number": "CD5678"}).status_code == (
        302
    )
    stale = web.post(
        edit,
        {
            **form,
            "batch_number": "",
            "vaccinated_by": "",
            "external_source": "Impfpass, Praxis Dr. Huber",
        },
    )
    assert CONFLICT in stale.get_data(as_text=True)
    assert comparison(stale) == [
        ("Chargennummer", "CD5678", "–"),
        ("Impfverantwortliche Ärzt:in", "Dr. Sabine Keller", "–"),
        ("Externe Stelle", "–", "Impfpass, Praxis Dr. Huber"),
    ]
    assert stored(services, Vaccination)[0].batch_number == "CD5678"


def test_outdated_examination_ignores_line_break_format(web, services):
    """Browser line breaks (CR LF) do not count as a difference."""
    url = new_record(web, services, "sabine.keller")
    result = "Allgemeinzustand gut.\r\nLabor ohne Befund."
    exam = {
        "measure_code": "VORS_CHECKUP",
        "performed_on": "01.12.2026",
        "result": result,
    }
    web.post(f"{url}/vorsorge/neu", exam)
    opened = stored(services, PerformedMeasure)[0]
    edit = f"{url}/vorsorge/{opened.id}"
    form = {**exam, "version": str(opened.version)}
    assert web.post(
        edit, {**form, "performed_on": "30.11.2026"}
    ).status_code == (302)
    stale = web.post(edit, form)
    assert comparison(stale) == [("Datum", "30.11.2026", "01.12.2026")]


def test_marks_and_badges_begin_with_a_capital_letter(web, services):
    """Short texts in badges begin with a capital letter (Ä-10)."""
    url = new_record(web, services)
    web.post(f"{url}/vitalwerte/neu", VITALS)
    register = page(web, f"{url}/vitalwerte")
    assert "Hochnormal" in register
    assert "hochnormal" not in register
