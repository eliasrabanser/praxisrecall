"""Tests of the family history in the register "Anamnese" (US-25, Ä-38).

The clock of the tests stands on 01.12.2026.
"""

import json
from html import escape

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.family_history import (
    MSG_DESIGNATION_REQUIRED,
    MSG_DUPLICATE,
    MSG_ENTRY_EXISTS,
    MSG_NONE_KNOWN_EXISTS,
)
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    FamilyHistoryEntry,
    UserAccount,
)
from tests.integration.test_conflicts import comparison
from tests.integration.test_history_export import new_record, page


def disease(web, url, relative, condition, designation="", onset_age=""):
    """Record a disease of a relative."""
    return web.post(
        f"{url}/anamnese/familie/neu",
        {
            "relative": relative,
            "condition": condition,
            "designation": designation,
            "onset_age": onset_age,
        },
    )


def none_known(web, url):
    """Document that no diseases in the family are known."""
    return web.post(f"{url}/anamnese/familie/keine-bekannt")


def lift(web, url, entry, day="01.12.2026"):
    """Lift an entry with a date."""
    return web.post(
        f"{url}/anamnese/familie/{entry.id}/aufheben",
        {"datum": day, "version": entry.version},
    )


def entries(services):
    """Return the stored entries ordered by their key."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(FamilyHistoryEntry).order_by(FamilyHistoryEntry.id)
        ).all()


def text_of(response):
    """Return a response as text."""
    return response.get_data(as_text=True)


def test_register_and_overview_list_first_degree_first(web, services):
    """Active entries, parents and siblings first (US-25, GR-40)."""
    url, _ = new_record(web, services)
    disease(web, url, "maternal_grandmother", "breast_cancer", "", "61")
    response = disease(web, url, "mother", "colorectal_cancer", "", "52")
    assert response.headers["Location"].endswith(f"{url}/anamnese")
    disease(web, url, "father", "diabetes", "Typ 2")
    register = page(web, f"{url}/anamnese")
    assert "Die Angabe zur Familienanamnese wurde gespeichert." in register
    rows = register.split('id="titel-familie"')[1].split("</table>")[0]
    assert rows.index("Mutter") < rows.index("Vater")
    assert rows.index("Vater") < rows.index("Großmutter mütterlicherseits")
    assert "<td><strong>Diabetes mellitus (Typ 2)</strong></td>" in rows
    assert "<td>52 Jahre</td>" in rows
    assert "<td>2.</td>" in rows
    overview = page(web, url)
    card = overview.split('id="titel-familie"')[1].split("</section>")[0]
    assert "Darmkrebs<span" in card
    assert "Mutter · 1. Grades · erkrankt mit 52" in card
    assert "Vater · 1. Grades</span>" in card
    assert card.index("Mutter") < card.index("Großmutter")


def test_overview_says_whether_anything_is_recorded(web, services):
    """The overview tells "nicht erfasst" from "keine bekannt" (GR-41)."""
    url, _ = new_record(web, services)
    card = page(web, url).split('id="titel-familie"')[1]
    assert "Nicht erfasst." in card.split("</section>")[0]
    assert none_known(web, url).status_code == 302
    card = page(web, url).split('id="titel-familie"')[1]
    assert "Keine Erkrankungen in der Familie bekannt." in card


def test_none_known_is_lifted_by_a_disease(web, services):
    """Recording a disease lifts "keine bekannt" (GR-41)."""
    url, _ = new_record(web, services)
    none_known(web, url)
    register = page(web, f"{url}/anamnese")
    assert "„Keine bekannt“ wurde dokumentiert." in register
    assert "<td><em>keine bekannt</em></td>" in register
    assert "„Keine bekannt“ dokumentieren" not in register
    none_known(web, url)
    register = page(web, f"{url}/anamnese")
    assert escape(MSG_NONE_KNOWN_EXISTS, quote=False) in register
    disease(web, url, "father", "coronary_disease", "", "58")
    stored = entries(services)
    assert len(stored) == 2
    assert stored[0].lifted_on.isoformat() == "2026-12-01"
    register = page(web, f"{url}/anamnese")
    earlier = register.split("Aufgehobene Angaben")[1]
    assert "<td>keine bekannt</td>" in earlier
    assert "01.12.2026 – 01.12.2026" in earlier
    none_known(web, url)
    register = page(web, f"{url}/anamnese")
    assert escape(MSG_ENTRY_EXISTS, quote=False) in register
    assert len(entries(services)) == 2


def test_entries_are_checked(web, services):
    """Table 6 and GR-40: names, ages and duplicates."""
    url, _ = new_record(web, services)
    disease(web, url, "mother", "colorectal_cancer")
    checks = [
        ("mother", "other", "", "", MSG_DESIGNATION_REQUIRED),
        ("mother", "stroke", "", "121", "zwischen 0 und 120"),
        ("", "stroke", "", "", "Bitte dieses Feld ausfüllen."),
        ("mother", "colorectal_cancer", "Kolon", "", MSG_DUPLICATE),
    ]
    for relative, condition, designation, age, message in checks:
        response = disease(web, url, relative, condition, designation, age)
        assert response.status_code == 200, (relative, condition)
        assert escape(message, quote=False) in text_of(response)
    assert len(entries(services)) == 1
    assert disease(web, url, "sister", "breast_cancer").status_code == 302
    assert disease(web, url, "sister", "breast_cancer").status_code == 302
    assert len(entries(services)) == 3


def test_form_offers_grouped_choices(web, services):
    """Relatives by degree, diseases by area (D05)."""
    url, _ = new_record(web, services)
    form = page(web, f"{url}/anamnese/familie/neu")
    assert '<optgroup label="Verwandte 1. Grades">' in form
    assert '<optgroup label="Verwandte 2. Grades">' in form
    assert '<optgroup label="Krebserkrankungen">' in form
    assert '<option value="other">Andere Erkrankung</option>' in form
    assert "none_known" not in form
    assert "„keine bekannt“ dokumentiert" in form


def test_correction_is_kept_in_the_change_history(web, services):
    """Correcting an entry writes a version (GR-07, US-18)."""
    url, _ = new_record(web, services)
    disease(web, url, "father", "prostate_cancer", "", "66")
    stored = entries(services)[0]
    form = page(web, f"{url}/anamnese/familie/{stored.id}")
    assert '<option value="father" selected>Vater</option>' in form
    assert 'value="66"' in form
    assert "Die Korrektur bleibt in der Änderungshistorie sichtbar." in form
    response = web.post(
        f"{url}/anamnese/familie/{stored.id}",
        {
            "relative": "paternal_grandfather",
            "condition": "prostate_cancer",
            "designation": "",
            "onset_age": "71",
            "version": stored.version,
        },
    )
    assert response.status_code == 302
    corrected = entries(services)[0]
    assert corrected.onset_age == 71
    history = page(web, f"{url}/historie/familienanamnese/{stored.id}")
    assert "Großvater väterlicherseits, Prostatakrebs" in history
    assert "Version 2" in history


def test_stale_form_is_rejected(web, services):
    """An entry changed meanwhile is not overwritten (GR-08)."""
    url, _ = new_record(web, services)
    disease(web, url, "father", "stroke", "", "70")
    stored = entries(services)[0]
    response = web.post(
        f"{url}/anamnese/familie/{stored.id}",
        {
            "relative": "mother",
            "condition": "stroke",
            "onset_age": "72",
            "version": stored.version + 1,
        },
    )
    assert "zwischenzeitlich" in text_of(response)
    assert comparison(response) == [
        ("Verwandtschaft", "Vater", "Mutter"),
        ("Erkrankungsalter", "70", "72"),
    ]
    assert entries(services)[0].onset_age == 70


def test_lifting_with_a_date(web, services):
    """Entries are lifted, not deleted (GR-41)."""
    url, _ = new_record(web, services)
    disease(web, url, "mother", "melanoma")
    stored = entries(services)[0]
    before = text_of(lift(web, url, stored, "30.11.2026"))
    assert "Das Datum darf nicht vor der Erfassung liegen." in before
    future = text_of(lift(web, url, stored, "02.12.2026"))
    assert "Das Datum darf nicht in der Zukunft liegen." in future
    assert lift(web, url, stored).status_code == 302
    register = page(web, f"{url}/anamnese")
    assert "Die Angabe wurde aufgehoben." in register
    earlier = register.split("Aufgehobene Angaben")[1]
    assert "Schwarzer Hautkrebs (Melanom)" in earlier
    lifted = entries(services)[0]
    assert lifted.lifted_on.isoformat() == "2026-12-01"
    response = web.client.get(f"{url}/anamnese/familie/{stored.id}")
    assert response.headers["Location"].endswith(f"{url}/anamnese")
    assert "Der Eintrag ist bereits aufgehoben." in page(
        web, f"{url}/anamnese"
    )
    assert lift(web, url, lifted).status_code == 302
    assert "Der Eintrag ist bereits aufgehoben." in page(
        web, f"{url}/anamnese"
    )
    corrected = web.post(
        f"{url}/anamnese/familie/{stored.id}",
        {
            "relative": "father",
            "condition": "melanoma",
            "version": lifted.version,
        },
    )
    assert corrected.status_code == 302
    assert "Der Eintrag ist bereits aufgehoben." in page(
        web, f"{url}/anamnese"
    )
    assert entries(services)[0].relative.value == "mother"


def test_none_known_cannot_be_edited(web, services):
    """The entry "keine bekannt" is only lifted (GR-41)."""
    url, _ = new_record(web, services)
    none_known(web, url)
    stored = entries(services)[0]
    address = f"{url}/anamnese/familie/{stored.id}"
    assert web.client.get(address).status_code == 404
    assert (
        "Bearbeiten</a>"
        not in page(web, f"{url}/anamnese").split('id="titel-familie"')[1]
    )


def test_medical_assistant_records_corrects_and_lifts(web, services):
    """MFA document the family history as well (table 7, Ä-38)."""
    url, _ = new_record(web, services)
    disease(web, url, "mother", "hypertension", "", "48")
    web.post("/abmelden")
    web.login("laura.weber")
    register = page(web, f"{url}/anamnese")
    assert "Erkrankung in der Familie erfassen</a>" in register
    assert (
        f'href="{url}/anamnese/familie/neu">Familienanamnese</a>' in register
    )
    assert "Versionen" not in register
    assert disease(web, url, "brother", "lung_disease").status_code == 302
    stored = entries(services)
    response = web.post(
        f"{url}/anamnese/familie/{stored[0].id}",
        {
            "relative": "mother",
            "condition": "hypertension",
            "onset_age": "45",
            "version": stored[0].version,
        },
    )
    assert response.status_code == 302
    assert lift(web, url, entries(services)[1]).status_code == 302
    with services.database.unit_of_work() as uow:
        authors = uow.session.scalars(
            select(UserAccount.username)
            .join(ChangeRecord, ChangeRecord.user_id == UserAccount.id)
            .where(ChangeRecord.entity_type == "family_history")
            .order_by(ChangeRecord.id)
        ).all()
    assert authors == [
        "sabine.keller",
        "laura.weber",
        "laura.weber",
        "laura.weber",
    ]


def test_administration_has_no_access(web, services):
    """The administration sees no medical content (US-17 AK 3)."""
    url, _ = new_record(web, services)
    disease(web, url, "mother", "hypertension")
    entry_id = entries(services)[0].id
    web.post("/abmelden")
    web.login("thomas.brandt")
    for address in (
        f"{url}/anamnese",
        f"{url}/anamnese/familie/neu",
        f"{url}/anamnese/familie/{entry_id}",
    ):
        assert web.client.get(address).status_code == 403
    assert none_known(web, url).status_code == 403


def test_foreign_entry_is_not_found(web, services):
    """Entries belong to their record."""
    url, patient_id = new_record(web, services)
    disease(web, url, "mother", "hypertension")
    entry = entries(services)[0]
    other = f"/patienten/{patient_id + 1}/anamnese/familie/{entry.id}"
    assert web.client.get(other).status_code == 404
    missing = f"{url}/anamnese/familie/{entry.id + 1}"
    assert web.client.get(missing).status_code == 404
    assert (
        web.post(
            f"{missing}/aufheben", {"datum": "01.12.2026", "version": 1}
        ).status_code
        == 404
    )


def test_form_is_protocolled(web, services):
    """Opening the form is an access to the record (NFA-03)."""
    url, patient_id = new_record(web, services)
    page(web, f"{url}/anamnese/familie/neu")
    with services.database.unit_of_work() as uow:
        actions = uow.session.scalars(
            select(AccessLogEntry.action).where(
                AccessLogEntry.patient_id == patient_id
            )
        ).all()
    assert AccessAction.VIEWED_ANAMNESIS in actions


def test_export_holds_the_family_history(web, services):
    """Export 1.3 lists every entry with degree and dates (US-20)."""
    url, _ = new_record(web, services)
    none_known(web, url)
    disease(web, url, "maternal_aunt", "other", "Glaukom", "60")
    content = json.loads(web.post(f"{url}/export").get_data().decode("utf-8"))
    assert content["formatversion"] == "1.3"
    assert content["familienanamnese"] == [
        {
            "verwandtschaft": None,
            "grad": None,
            "erkrankung": "keine bekannt",
            "bezeichnung": None,
            "erkrankungsalter": None,
            "erfasstAm": "2026-12-01",
            "aufgehobenAm": "2026-12-01",
        },
        {
            "verwandtschaft": "Tante mütterlicherseits",
            "grad": 2,
            "erkrankung": "Andere Erkrankung",
            "bezeichnung": "Glaukom",
            "erkrankungsalter": 60,
            "erfasstAm": "2026-12-01",
            "aufgehobenAm": None,
        },
    ]
