"""Tests of the access protocol view (US-19, dialog D13)."""

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.persistence.models import UserAccount
from praxisrecall.services.audit_service import PAGE_SIZE

URL = "/verwaltung/zugriffsprotokoll"


def table(response):
    """Return the table body of the protocol page."""
    page = response.get_data(as_text=True)
    return page.split("<tbody>")[1].split("</tbody>")[0]


def user_id(services, username):
    """Return the primary key of an account."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount.id).where(UserAccount.username == username)
        )


def test_protocol_shows_actions_newest_first(web, clock):
    """Entries show person and action, the newest first (US-19)."""
    web.login("sabine.keller")
    web.post("/abmelden")
    clock.advance(minutes=1)
    web.login("thomas.brandt")
    rows = table(web.client.get(URL))
    assert rows.index("Thomas Brandt") < rows.index("Dr. Sabine Keller")
    assert "Anmeldung" in rows
    assert "Abmeldung" in rows


def test_protocol_can_be_filtered_by_person(web, services):
    """The protocol is filterable by person (US-19)."""
    web.login("sabine.keller")
    web.post("/abmelden")
    web.login("thomas.brandt")
    keller = user_id(services, "sabine.keller")
    rows = table(web.client.get(f"{URL}?benutzer={keller}"))
    assert "Dr. Sabine Keller" in rows
    assert "Thomas Brandt" not in rows


def test_protocol_can_be_filtered_by_period(web, clock):
    """The protocol is filterable by period (US-19)."""
    web.login("sabine.keller")
    web.post("/abmelden")
    clock.advance(days=2)
    web.login("thomas.brandt")
    rows = table(web.client.get(f"{URL}?von=2026-12-03&bis=2026-12-03"))
    assert "Thomas Brandt" in rows
    assert "Dr. Sabine Keller" not in rows


def test_invalid_period_is_reported(web):
    """Invalid filters lead to German messages instead of errors."""
    web.login("thomas.brandt")
    reversed_period = web.client.get(f"{URL}?von=2026-12-05&bis=2026-12-01")
    assert "Das Ende des Zeitraums" in reversed_period.get_data(as_text=True)
    broken = web.client.get(f"{URL}?von=kaputt")
    assert "Bitte ein gültiges Datum eingeben." in broken.get_data(
        as_text=True
    )


def test_medical_roles_cannot_open_protocol(web):
    """Only the administration reads the protocol (table 7)."""
    web.login("sabine.keller")
    assert web.client.get(URL).status_code == 403


def test_protocol_pages_through_older_entries(web, services):
    """Long protocols are split into pages of 50 entries."""
    keller = user_id(services, "sabine.keller")
    for _ in range(PAGE_SIZE + 5):
        services.audit.record(keller, AccessAction.LOGIN)
    web.login("thomas.brandt")
    first = web.client.get(URL).get_data(as_text=True)
    assert "Ältere Einträge" in first
    second = web.client.get(f"{URL}?seite=2").get_data(as_text=True)
    assert "Neuere Einträge" in second
