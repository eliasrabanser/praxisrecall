"""Tests of the risk factors in the register "Anamnese" (US-24, Ä-37).

The clock of the tests stands on 01.12.2026; Anna Berger was born on
12.04.1968.
"""

import json
from html import escape

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.risk_factors import (
    MSG_BEFORE_BIRTH,
    MSG_NEVER_TAKEN,
    MSG_SINCE_REQUIRED,
)
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    RiskFactor,
    UserAccount,
)
from tests.integration.test_conflicts import comparison
from tests.integration.test_history_export import new_record, page


def smoking(web, url, amount, since):
    """Record an entry of smoking."""
    return web.post(
        f"{url}/anamnese/rauchen/neu",
        {"amount": amount, "since": since},
    )


def alcohol(web, url, amount, since):
    """Record an entry of alcohol."""
    return web.post(
        f"{url}/anamnese/alkohol/neu",
        {"amount": amount, "since": since},
    )


def entries(services):
    """Return the stored entries ordered by their key."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(RiskFactor).order_by(RiskFactor.id)
        ).all()


def former_smoker(web, url):
    """Record 20 cigarettes from 1990, 10 from 03.2015, none from 06.2024."""
    smoking(web, url, "20", "1990")
    smoking(web, url, "10", "03.2015")
    return smoking(web, url, "0", "06.2024")


def test_course_state_and_pack_years_of_smoking(web, services):
    """A new entry replaces the earlier one from its beginning (GR-38)."""
    url, _ = new_record(web, services)
    response = former_smoker(web, url)
    assert response.headers["Location"].endswith(f"{url}/anamnese")
    register = page(web, f"{url}/anamnese")
    assert "Die Angabe zum Rauchen wurde gespeichert." in register
    assert "<dd>rauchfrei seit 06.2024</dd>" in register
    # 25.16 years with one pack and 9.25 years with half a pack (GR-39).
    assert '<span class="mono">29,8</span>' in register
    rows = register.split("<caption")[1].split("</table>")[0]
    assert rows.index("seit 06.2024") < rows.index("03.2015 bis 06.2024")
    assert rows.index("03.2015 bis 06.2024") < rows.index("1990 bis 03.2015")
    assert "<td>nicht geraucht</td>" in rows
    assert "<td>20 Zigaretten pro Tag</td>" in rows
    overview = page(web, url)
    assert "rauchfrei seit 06.2024" in overview
    assert "29,8 Packungsjahre" in overview
    assert "<dt>Alkohol</dt>\n      <dd>nicht erfasst</dd>" in overview


def test_amount_zero_without_beginning_means_never(web, services):
    """Never drank alcohol; such an entry exists only once (GR-38)."""
    url, _ = new_record(web, services)
    assert alcohol(web, url, "0", "").status_code == 302
    assert "<dd>trinkt keinen Alkohol</dd>" in page(web, f"{url}/anamnese")
    second = alcohol(web, url, "0", "").get_data(as_text=True)
    assert escape(MSG_NEVER_TAKEN, quote=False) in second
    assert len(entries(services)) == 1


def test_amounts_and_beginnings_are_checked(web, services):
    """Table 6: limits, beginning above 0, not before birth."""
    url, _ = new_record(web, services)
    checks = [
        (smoking, "101", "2005", "Bitte einen Wert zwischen 0 und 100"),
        (alcohol, "201", "2005", "Bitte einen Wert zwischen 0 und 200"),
        (alcohol, "7", "", MSG_SINCE_REQUIRED),
        (smoking, "10", "1967", MSG_BEFORE_BIRTH),
        (smoking, "10", "2027", "Das Datum darf nicht in der Zukunft"),
        (smoking, "10", "13.2020", "einen Monat (MM.JJJJ)"),
    ]
    for record, amount, since, message in checks:
        response = record(web, url, amount, since)
        assert response.status_code == 200, (amount, since)
        assert escape(message, quote=False) in response.get_data(as_text=True)
    assert entries(services) == []


def test_correction_is_kept_in_the_change_history(web, services):
    """Correcting an entry writes a version (GR-07, US-18)."""
    url, _ = new_record(web, services)
    smoking(web, url, "10", "2015")
    stored = entries(services)[0]
    form = page(web, f"{url}/anamnese/risikofaktoren/{stored.id}")
    assert 'value="2015"' in form
    assert "Die Korrektur bleibt in der Änderungshistorie sichtbar." in form
    response = web.post(
        f"{url}/anamnese/risikofaktoren/{stored.id}",
        {"amount": "12", "since": "03.2015", "version": stored.version},
    )
    assert response.status_code == 302
    corrected = entries(services)[0]
    assert (corrected.amount, corrected.since) == (12, "2015-03")
    history = page(web, f"{url}/historie/risikofaktor/{stored.id}")
    assert "Rauchen, 12 Zigaretten pro Tag seit 03.2015" in history
    assert "03.2015" in history and "2015" in history


def test_stale_form_is_rejected(web, services):
    """An entry changed meanwhile is not overwritten (GR-08)."""
    url, _ = new_record(web, services)
    smoking(web, url, "10", "2015")
    stored = entries(services)[0]
    response = web.post(
        f"{url}/anamnese/risikofaktoren/{stored.id}",
        {"amount": "12", "since": "2015", "version": stored.version + 1},
    )
    assert "zwischenzeitlich" in response.get_data(as_text=True)
    assert comparison(response) == [("Zigaretten pro Tag", "10", "12")]
    assert entries(services)[0].amount == 10


def test_medical_assistant_records_and_corrects(web, services):
    """MFA document smoking and alcohol as well (table 7, Ä-37)."""
    url, _ = new_record(web, services)
    smoking(web, url, "10", "2015")
    entry_id = entries(services)[0].id
    web.post("/abmelden")
    web.login("laura.weber")
    register = page(web, f"{url}/anamnese")
    assert "Angabe zum Rauchen erfassen</a>" in register
    assert f'href="{url}/anamnese">Risikofaktor</a>' in register
    assert "Versionen" not in register
    assert alcohol(web, url, "4", "2010").status_code == 302
    response = web.post(
        f"{url}/anamnese/risikofaktoren/{entry_id}",
        {"amount": "8", "since": "2015", "version": 1},
    )
    assert response.status_code == 302
    register = page(web, f"{url}/anamnese")
    assert "<dd>8 Zigaretten pro Tag seit 2015</dd>" in register
    assert "<dd>4 Standardgläser pro Woche seit 2010</dd>" in register
    with services.database.unit_of_work() as uow:
        authors = uow.session.scalars(
            select(UserAccount.username)
            .join(ChangeRecord, ChangeRecord.user_id == UserAccount.id)
            .where(ChangeRecord.entity_type == "risk_factor")
            .order_by(ChangeRecord.id)
        ).all()
    assert authors == ["sabine.keller", "laura.weber", "laura.weber"]


def test_administration_has_no_access(web, services):
    """The administration sees no medical content (US-17 AK 3)."""
    url, _ = new_record(web, services)
    web.post("/abmelden")
    web.login("thomas.brandt")
    assert web.client.get(f"{url}/anamnese").status_code == 403


def test_unknown_kind_and_foreign_entry(web, services):
    """Only smoking and alcohol; entries belong to their record."""
    url, patient_id = new_record(web, services)
    assert web.client.get(f"{url}/anamnese/joggen/neu").status_code == 404
    smoking(web, url, "10", "2015")
    entry_id = entries(services)[0].id
    other = f"/patienten/{patient_id + 1}/anamnese/risikofaktoren/{entry_id}"
    assert web.client.get(other).status_code == 404


def test_register_is_protocolled_and_part_of_the_record(web, services):
    """Opening is protocolled (NFA-03); tab and menu lead there."""
    url, patient_id = new_record(web, services)
    register = page(web, f"{url}/anamnese")
    assert 'data-label="Anamnese" aria-current="page"' in register
    assert f'href="{url}/anamnese">Risikofaktor</a>' in register
    with services.database.unit_of_work() as uow:
        actions = uow.session.scalars(
            select(AccessLogEntry.action).where(
                AccessLogEntry.patient_id == patient_id
            )
        ).all()
    assert AccessAction.VIEWED_ANAMNESIS in actions


def test_export_holds_the_risk_factors(web, services):
    """Export 1.2 lists the entries with unit and beginning (US-20)."""
    url, _ = new_record(web, services)
    alcohol(web, url, "3", "12.06.2024")
    former_smoker(web, url)
    alcohol(web, url, "0", "")
    content = json.loads(web.post(f"{url}/export").get_data().decode("utf-8"))
    assert content["risikofaktoren"] == [
        {
            "art": "Rauchen",
            "menge": 20,
            "einheit": "Zigaretten pro Tag",
            "seit": "1990",
        },
        {
            "art": "Rauchen",
            "menge": 10,
            "einheit": "Zigaretten pro Tag",
            "seit": "2015-03",
        },
        {
            "art": "Rauchen",
            "menge": 0,
            "einheit": "Zigaretten pro Tag",
            "seit": "2024-06",
        },
        {
            "art": "Alkohol",
            "menge": 0,
            "einheit": "Standardgläser pro Woche",
            "seit": None,
        },
        {
            "art": "Alkohol",
            "menge": 3,
            "einheit": "Standardgläser pro Woche",
            "seit": "2024-06-12",
        },
    ]
