"""Tests of refused measures in record and overview (US-31, Ä-34).

A doctor documents in the overview of the record (D04) that a person
refuses a due measure after being informed. Until the follow-up the
hint rests with the status "abgelehnt" (GR-35) and does not count as
overdue (GR-28); afterwards the recall check opens it again.
"""

import json
import re
from datetime import date

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.recall import HintKind, HintStatus
from praxisrecall.domain.refusals import (
    MSG_FOLLOW_UP_ORDER,
    MSG_WITHDRAWN_BEFORE,
)
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    MeasureRefusal,
    Patient,
)
from praxisrecall.services.export_service import FORMAT_VERSION
from praxisrecall.services.measure_service import MSG_HINT_NOT_OPEN
from tests.integration.test_conflicts import SAME, comparison
from tests.integration.test_recall import (
    ANNA,
    hint,
    key_of,
    page,
    switch,
    vaccinate,
)

#: Rules of the check-up from 35 years, the tetanus booster and the
#: influenza vaccination from 60 years (table 3).
CHECKUP, TETANUS, INFLUENZA = 2, 3, 4
KLAUS = {
    "first_name": "Klaus",
    "last_name": "Hoffmann",
    "birth_date": "30.06.1950",
    "sex": "male",
    "insurance_type": "statutory",
    "insurance_number": "D564738291",
}
#: Category and number of hints in the filter bar of D09.
FILTER_COUNT = re.compile(
    r'filter=([a-z]+)"[^>]*>[^<]*<span class="due-count[^"]*">(\d+)'
)
EXPLANATION = (
    "Über Inhalt und Nutzen der Gesundheitsuntersuchung aufgeklärt.\n"
    "Möchte die Untersuchung derzeit nicht."
)


def prepare(web, services, person=ANNA) -> int:
    """Log in as doctor, create a person, open the record, return the key."""
    web.login("sabine.keller")
    web.post("/patienten/neu", person)
    patient_id = key_of(services, Patient, last_name=person["last_name"])
    page(web, f"/patienten/{patient_id}")
    return patient_id


def refusal_form(patient_id: int, hint_id: int) -> str:
    """Return the address of the form for a refusal of a hint."""
    return f"/patienten/{patient_id}/ablehnungen/neu?hinweis={hint_id}"


def text(web, url: str) -> str:
    """Return a page whose address may carry a query string."""
    return web.client.get(url).get_data(as_text=True)


def listed(patient_id: int) -> str:
    """Return the link of a person in the table of D09."""
    return f'class="due-person" href="/patienten/{patient_id}"'


def refuse(web, patient_id, hint_id, **changes):
    """Document a refusal of the hint with today's presets."""
    values = {
        "refused_on": "01.12.2026",
        "follow_up_on": "01.12.2027",
        "explanation": EXPLANATION,
        **changes,
    }
    return web.post(refusal_form(patient_id, hint_id), values)


def refusals(services) -> list[MeasureRefusal]:
    """Return the stored refusals."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(MeasureRefusal).order_by(MeasureRefusal.id)
        ).all()


def counts(web) -> dict[str, str]:
    """Return the numbers of the filter bar of D09."""
    return dict(FILTER_COUNT.findall(page(web, "/faelligkeiten")))


def test_doctor_documents_a_refusal_from_the_overview(web, services):
    """AK 1: from an open hint, with presets and the informing doctor."""
    anna = prepare(web, services)
    overdue = hint(services, anna, CHECKUP)
    overview = page(web, f"/patienten/{anna}")
    assert refusal_form(anna, overdue.id) in overview
    form = text(web, refusal_form(anna, overdue.id))
    assert "Ablehnung dokumentieren" in form
    assert "Gesundheitsuntersuchung" in form and "VORS_CHECKUP" in form
    assert 'value="01.12.2026"' in form
    assert 'value="01.12.2027"' in form
    response = refuse(web, anna, overdue.id)
    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/patienten/{anna}")
    (stored,) = refusals(services)
    assert stored.measure_code == "VORS_CHECKUP"
    assert stored.explanation == EXPLANATION
    assert stored.withdrawn_on is None
    with services.database.unit_of_work() as uow:
        doctor = uow.session.get(type(stored), stored.id).informed_by
        assert doctor.display_name == "Dr. Sabine Keller"


def test_declined_hint_rests_and_is_not_overdue(web, services):
    """AK 2: status, symbol and follow-up in D04 and D09 (GR-28)."""
    anna = prepare(web, services)
    overdue = hint(services, anna, CHECKUP)
    assert services.recall.overdue_count() == 1
    refuse(web, anna, overdue.id)
    declined = hint(services, anna, CHECKUP)
    assert declined.id == overdue.id
    assert declined.status is HintStatus.DECLINED
    assert declined.kind is HintKind.OVERDUE
    assert declined.refusal_id == refusals(services)[0].id
    assert services.recall.overdue_count() == 0
    overview = page(web, f"/patienten/{anna}")
    assert 'class="chip chip-declined"' in overview
    assert "Abgelehnt nach Aufklärung am" in overview
    assert "Wiedervorlage" in overview and "01.12.2027" in overview
    assert f"hinweis={overdue.id}" not in overview
    listing = page(web, "/faelligkeiten", filter="abgelehnt")
    assert listed(anna) in listing and "01.12.2027" in listing
    assert "Termin anlegen" not in listing
    numbers = counts(web)
    assert numbers["abgelehnt"] == "1"
    assert numbers["ueberfaellig"] == "0"
    overdue_list = page(web, "/faelligkeiten", filter="ueberfaellig")
    assert listed(anna) not in overdue_list
    assert listed(anna) in page(web, "/faelligkeiten")
    start = page(web, "/")
    assert "Abgelehnt" in start


def test_hint_opens_again_on_the_follow_up_day(web, services, clock):
    """AK 3: the check opens the hint at the follow-up (GR-35)."""
    anna = prepare(web, services)
    refuse(web, anna, hint(services, anna, CHECKUP).id)
    clock.advance(days=364)
    web.login("sabine.keller")
    page(web, f"/patienten/{anna}")
    assert hint(services, anna, CHECKUP).status is HintStatus.DECLINED
    clock.advance(days=1)
    web.login("sabine.keller")
    overview = page(web, f"/patienten/{anna}")
    reopened = hint(services, anna, CHECKUP)
    assert reopened.status is HintStatus.OPEN
    assert reopened.kind is HintKind.OVERDUE
    assert reopened.refusal_id is None
    assert "Ablehnung dokumentieren" in overview
    register = page(web, f"/patienten/{anna}/vorsorge")
    assert "Wiedervorlage erreicht" in register


def test_measure_after_the_refusal_ends_it(web, services, clock):
    """GR-35: a vaccination given later ends the refusal early."""
    klaus = prepare(web, services, KLAUS)
    influenza = hint(services, klaus, INFLUENZA)
    refuse(
        web,
        klaus,
        influenza.id,
        follow_up_on="01.12.2028",
        explanation="Über die Grippeschutzimpfung aufgeklärt. Lehnt ab.",
    )
    assert hint(services, klaus, INFLUENZA).status is HintStatus.DECLINED
    vaccinate(web, klaus, "01.12.2026", code="IMPF_INFLUENZA")
    assert hint(services, klaus, INFLUENZA) is None
    register = page(web, f"/patienten/{klaus}/impfungen")
    assert "Abgelehnte Impfungen" in register
    assert "Maßnahme durchgeführt am 01.12.2026" in register
    clock.advance(days=340)
    web.login("sabine.keller")
    page(web, f"/patienten/{klaus}")
    due_again = hint(services, klaus, INFLUENZA)
    assert due_again.status is HintStatus.OPEN
    assert due_again.kind is HintKind.DUE


def test_withdrawal_opens_the_hint_and_keeps_the_history(web, services):
    """AK 4: correction with history; withdrawal on the same day."""
    anna = prepare(web, services)
    refuse(web, anna, hint(services, anna, CHECKUP).id)
    (stored,) = refusals(services)
    url = f"/patienten/{anna}/ablehnungen/{stored.id}"
    form = page(web, url)
    assert "Zurückgenommen am" in form
    assert "aufgeklärt von Dr. Sabine Keller" in form
    response = web.post(
        url,
        {
            "version": str(stored.version),
            "refused_on": "01.12.2026",
            "follow_up_on": "01.12.2027",
            "explanation": EXPLANATION,
            "withdrawn_on": "01.12.2026",
        },
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/patienten/{anna}/vorsorge")
    assert hint(services, anna, CHECKUP).status is HintStatus.OPEN
    register = page(web, f"/patienten/{anna}/vorsorge")
    assert "zurückgenommen am 01.12.2026" in register
    versions = page(web, f"/patienten/{anna}/historie/ablehnung/{stored.id}")
    assert "Ablehnung" in versions
    assert "Zurückgenommen am" in versions
    with services.database.unit_of_work() as uow:
        changes = uow.session.scalars(
            select(ChangeRecord).where(ChangeRecord.entity_type == "refusal")
        ).all()
    assert len(changes) == 2
    assert json.loads(changes[1].new_content)["withdrawn_on"] == "2026-12-01"


def test_refusal_is_part_of_register_protocol_and_export(web, services):
    """AK 4: listed in the register, protocolled and exported."""
    anna = prepare(web, services)
    refuse(web, anna, hint(services, anna, CHECKUP).id)
    register = page(web, f"/patienten/{anna}/vorsorge")
    assert "Abgelehnte Untersuchungen" in register
    assert "Möchte die Untersuchung derzeit nicht." in register
    assert "gilt bis zur Wiedervorlage" in register
    assert "Abgelehnte Impfungen" not in page(
        web, f"/patienten/{anna}/impfungen"
    )
    history = page(web, f"/patienten/{anna}/historie")
    assert "Ablehnung" in history
    with services.database.unit_of_work() as uow:
        actions = uow.session.scalars(
            select(AccessLogEntry.action).where(
                AccessLogEntry.patient_id == anna
            )
        ).all()
    assert AccessAction.ENTRY_CREATED in actions
    content = json.loads(
        web.post(f"/patienten/{anna}/export").get_data().decode("utf-8")
    )
    assert content["formatversion"] == FORMAT_VERSION
    assert content["ablehnungen"] == [
        {
            "massnahmeCode": "VORS_CHECKUP",
            "abgelehntAm": "2026-12-01",
            "wiedervorlageAm": "2027-12-01",
            "aufklaerung": EXPLANATION,
            "aufgeklaertVon": "Dr. Sabine Keller",
            "zurueckgenommenAm": None,
        }
    ]


def test_medical_assistant_sees_but_cannot_document(web, services):
    """AK 5: MFA read status and refusal, but change nothing."""
    anna = prepare(web, services)
    overdue = hint(services, anna, CHECKUP)
    switch(web, "laura.weber")
    assert "Ablehnung dokumentieren" not in page(web, f"/patienten/{anna}")
    assert web.client.get(refusal_form(anna, overdue.id)).status_code == 403
    assert refuse(web, anna, overdue.id).status_code == 403
    switch(web, "sabine.keller")
    refuse(web, anna, overdue.id)
    (stored,) = refusals(services)
    switch(web, "laura.weber")
    overview = page(web, f"/patienten/{anna}")
    assert 'class="chip chip-declined"' in overview
    register = page(web, f"/patienten/{anna}/vorsorge")
    assert "Abgelehnte Untersuchungen" in register
    assert f"/ablehnungen/{stored.id}" not in register
    edit = f"/patienten/{anna}/ablehnungen/{stored.id}"
    assert web.client.get(edit).status_code == 403
    switch(web, "thomas.brandt")
    assert web.client.get(edit).status_code == 403


def test_refusal_needs_an_open_due_hint_of_the_record(web, services):
    """Only open due or overdue hints of the same record (GR-35)."""
    anna = prepare(web, services)
    klaus = prepare(web, services, KLAUS)
    incomplete = hint(services, anna, TETANUS)
    assert incomplete.kind is HintKind.INCOMPLETE
    response = web.client.get(refusal_form(anna, incomplete.id))
    assert response.status_code == 302
    assert MSG_HINT_NOT_OPEN in page(web, f"/patienten/{anna}")
    other = hint(services, klaus, CHECKUP)
    assert web.client.get(refusal_form(anna, other.id)).status_code == 404
    assert web.client.get(refusal_form(anna, 9999)).status_code == 404
    url = f"/patienten/{anna}/ablehnungen/neu?hinweis=x"
    assert web.client.get(url).status_code == 404
    overdue = hint(services, anna, CHECKUP)
    refuse(web, anna, overdue.id)
    assert refuse(web, anna, overdue.id).status_code == 302
    assert len(refusals(services)) == 1


def test_invalid_refusal_keeps_the_form(web, services):
    """Table 6: messages at the fields, nothing is stored."""
    anna = prepare(web, services)
    overdue = hint(services, anna, CHECKUP)
    response = refuse(
        web, anna, overdue.id, follow_up_on="01.12.2026", explanation=""
    )
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert MSG_FOLLOW_UP_ORDER in text
    assert "Bitte dieses Feld ausfüllen." in text
    assert refusals(services) == []
    assert hint(services, anna, CHECKUP).status is HintStatus.OPEN


def test_corrections_are_checked_and_unchanged_saves_add_nothing(
    web, services
):
    """GR-36 in the edit form; saving without change adds no version."""
    anna = prepare(web, services)
    refuse(web, anna, hint(services, anna, CHECKUP).id)
    (stored,) = refusals(services)
    url = f"/patienten/{anna}/ablehnungen/{stored.id}"
    values = {
        "version": str(stored.version),
        "refused_on": "01.12.2026",
        "follow_up_on": "01.12.2027",
        "explanation": EXPLANATION,
        "withdrawn_on": "30.11.2026",
    }
    response = web.post(url, values)
    assert response.status_code == 200
    assert MSG_WITHDRAWN_BEFORE in response.get_data(as_text=True)
    assert web.post(url, {**values, "withdrawn_on": ""}).status_code == 302
    with services.database.unit_of_work() as uow:
        changes = uow.session.scalars(
            select(ChangeRecord).where(ChangeRecord.entity_type == "refusal")
        ).all()
    assert len(changes) == 1
    assert hint(services, anna, CHECKUP).status is HintStatus.DECLINED
    response = web.post(url, {**values, "version": "0", "withdrawn_on": ""})
    assert "zwischenzeitlich von einer anderen Person" in response.get_data(
        as_text=True
    )
    assert SAME in response.get_data(as_text=True)
    assert comparison(response) == []
    changed = web.post(
        url,
        {
            **values,
            "version": "0",
            "follow_up_on": "01.06.2027",
            "withdrawn_on": "",
        },
    )
    assert comparison(changed) == [
        ("Wiedervorlage am", "01.12.2027", "01.06.2027")
    ]
    missing = web.client.get(f"/patienten/{anna}/ablehnungen/999")
    assert missing.status_code == 404


def test_latest_follow_up_counts_for_several_refusals(web, services):
    """Of two applying refusals of one measure the later follow-up counts."""
    anna = prepare(web, services)
    with services.database.unit_of_work(write=True) as uow:
        for follow_up_on in (date(2027, 12, 1), date(2027, 6, 1)):
            uow.session.add(
                MeasureRefusal(
                    patient_id=anna,
                    measure_code="VORS_CHECKUP",
                    refused_on=date(2026, 12, 1),
                    follow_up_on=follow_up_on,
                    explanation="Lehnt ab.",
                    informed_by_id=1,
                )
            )
    overview = page(web, f"/patienten/{anna}")
    first, _ = refusals(services)
    assert hint(services, anna, CHECKUP).refusal_id == first.id
    assert "01.12.2027" in overview
