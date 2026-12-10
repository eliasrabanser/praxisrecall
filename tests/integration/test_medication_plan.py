"""Tests of the medication plan to take home (US-26, Ä-35).

Doctors and medical assistants open the plan from the register of
medications; only doctors change the medication itself. It lists the
current medication with the times of day (GR-37), the allergies of the
person, the printing doctor and the day; the browser prints it or saves
it as PDF (AE-37). Its creation is protocolled (NFA-03).
"""

import re

from praxisrecall.domain.audit import AccessAction
from tests.integration.test_recall import switch
from tests.integration.test_record import (
    actions,
    medication,
    new_patient,
    page,
)

#: Current, discontinued and external medication of the test person.
MEDICATIONS = (
    {"substance": "Metformin", "schedule": "1-0-1"},
    {
        "substance": "Levothyroxin",
        "dosage": "75 µg",
        "schedule": "1-0-0, nüchtern",
        "start_date": "15.05.2020",
    },
    {
        "substance": "Salbutamol Dosieraerosol",
        "dosage": "100 µg",
        "schedule": "bei Bedarf",
    },
    {
        "substance": "Ibuprofen",
        "dosage": "400 mg",
        "schedule": "bei Bedarf",
        "end_date": "30.11.2026",
    },
    {
        "substance": "Apixaban",
        "dosage": "5 mg",
        "schedule": "1-0-1",
        "prescribed_by": "",
        "external_source": "Kardiologische Facharztpraxis",
    },
)


def prepared(web, services):
    """Create the test person with allergy and medication."""
    url, patient_id = new_patient(web, services)
    web.post(
        f"{url}/allergien", {"trigger": "Penicillin", "reaction": "Exanthem"}
    )
    for changes in MEDICATIONS:
        response = web.post(
            f"{url}/medikation/neu", medication(services, **changes)
        )
        assert response.status_code == 302
    return url, patient_id


def rows(text: str) -> list[list[str]]:
    """Return the cells of the table rows of the plan as text."""
    found = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.DOTALL):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.DOTALL)
        found.append([re.sub(r"<[^>]+>", "", cell).strip() for cell in cells])
    return found


def test_doctor_opens_the_plan_from_the_register(web, services):
    """AK 1: button in the register; person, allergies, author, day."""
    url, patient_id = prepared(web, services)
    assert f"{url}/medikationsplan" in page(web, f"{url}/medikation")
    response = web.client.get(f"{url}/medikationsplan")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    text = response.get_data(as_text=True)
    assert "<title>Medikationsplan Berger, Anna – PraxisRecall</title>" in text
    assert "Anna Berger" in text and "12.04.1968" in text
    assert "Dr. Sabine Keller" in text and "01.12.2026" in text
    assert "<strong>Penicillin</strong> (Exanthem)" in text
    assert 'class="sidebar"' not in text
    assert "data-print hidden" in text
    assert actions(services, patient_id)[-1] == (
        AccessAction.MEDICATION_PLAN_CREATED
    )
    assert AccessAction.MEDICATION_PLAN_CREATED.label == (
        "Medikationsplan erstellt"
    )


def test_plan_lists_current_medication_with_times_of_day(web, services):
    """AK 1–3: by substance, as-needed section, no discontinued entry."""
    url, _ = prepared(web, services)
    table = rows(page(web, f"{url}/medikationsplan"))
    assert table[0][:7] == [
        "Wirkstoff",
        "Dosierung",
        "morgens",
        "mittags",
        "abends",
        "zur Nacht",
        "Hinweise",
    ]
    assert table[1] == [
        "Apixaban",
        "5 mg",
        "1",
        "0",
        "1",
        "0",
        "",
        "01.03.2019",
        "Kardiologische Facharztpraxis",
    ]
    assert table[2][0] == "Levothyroxin"
    assert table[2][2:7] == ["1", "0", "0", "0", "nüchtern"]
    assert table[3][0] == "Metformin"
    assert table[3][-1] == "Dr. Sabine Keller"
    assert table[4] == ["Bei Bedarf"]
    assert table[5][:7] == [
        "Salbutamol Dosieraerosol",
        "100 µg",
        "",
        "",
        "",
        "",
        "bei Bedarf",
    ]
    assert len(table) == 6
    assert "Ibuprofen" not in page(web, f"{url}/medikationsplan")


def test_plan_without_medication_or_allergies(web, services):
    """An empty plan says so instead of showing an empty table."""
    url, _ = new_patient(web, services)
    text = page(web, f"{url}/medikationsplan")
    assert "Keine aktuelle Medikation dokumentiert." in text
    assert "nicht erfasst" in text
    assert "Bei Bedarf" not in text
    web.post(f"{url}/allergien/keine-bekannt")
    assert "keine bekannt" in page(web, f"{url}/medikationsplan")


def test_medical_assistants_print_but_do_not_change(web, services):
    """AK 5: MFA print the plan again, the administration cannot."""
    url, patient_id = prepared(web, services)
    switch(web, "laura.weber")
    register = page(web, f"{url}/medikation")
    assert f"{url}/medikationsplan" in register
    assert "Medikation hinzufügen" not in register
    text = page(web, f"{url}/medikationsplan")
    assert "<dt>ausgedruckt von</dt><dd>Laura Weber</dd>" in text
    assert "Metformin" in text and "Dr. Sabine Keller" in text
    assert actions(services, patient_id)[-1] == (
        AccessAction.MEDICATION_PLAN_CREATED
    )
    switch(web, "thomas.brandt")
    assert web.client.get(f"{url}/medikationsplan").status_code == 403
    switch(web, "sabine.keller")
    missing = web.client.get("/patienten/999/medikationsplan")
    assert missing.status_code == 404
