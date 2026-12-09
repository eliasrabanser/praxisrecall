"""Tests of the lists below the navigation (Ä-33, AE-35).

Ärzt:innen and MFA see the records they opened last ("Zuletzt
geöffnet", mock-ups of D04, D08 and D09); the administration sees the
recall rules and accounts it changed last ("Zuletzt bearbeitet").
"""

import re

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from praxisrecall.persistence.models import Patient
from praxisrecall.services.recent_service import first_distinct
from tests.integration.test_recall import rule_form
from tests.integration.test_user_administration import NEW_ACCOUNT

PERSONS = {
    "Berger": ("Anna", "12.04.1968", "A123456789"),
    "Huber": ("Bernd", "03.09.1959", "B987654321"),
    "Yilmaz": ("Murat", "21.01.1975", "C192837465"),
    "Hoffmann": ("Klaus", "30.06.1950", "D564738291"),
}
SECTION = re.compile(
    r'<nav class="sidebar-recent"[^>]*>(.*?)</nav>', re.DOTALL
)


def create_persons(web, services) -> dict[str, int]:
    """Create the persons as doctor and return their primary keys."""
    web.login("sabine.keller")
    for last_name, (first_name, born, number) in PERSONS.items():
        web.post(
            "/patienten/neu",
            {
                "first_name": first_name,
                "last_name": last_name,
                "birth_date": born,
                "sex": "female",
                "insurance_type": "statutory",
                "insurance_number": number,
            },
        )
    with services.database.unit_of_work() as uow:
        return {
            patient.last_name: patient.id
            for patient in uow.session.scalars(select(Patient))
        }


def recent(web, path="/") -> tuple[str | None, list[str]]:
    """Return title and entries of the list on a page."""
    page = web.client.get(path).get_data(as_text=True)
    section = SECTION.search(page)
    if section is None:
        return None, []
    title = re.search(r'id="zuletzt-titel">([^<]*)<', section[1])[1]
    entries = re.findall(
        r'class="sidebar-recent-link"[^>]*>([^<]*)<', section[1]
    )
    return title, entries


def test_records_opened_last_come_first(web, services):
    """Three records, the latest on top, as in the mock-ups."""
    ids = create_persons(web, services)
    for name in ("Berger", "Huber", "Yilmaz", "Hoffmann"):
        web.client.get(f"/patienten/{ids[name]}")
    assert recent(web) == (
        "Zuletzt geöffnet",
        ["Hoffmann, Klaus", "Yilmaz, Murat", "Huber, Bernd"],
    )
    web.client.get(f"/patienten/{ids['Huber']}/diagnosen")
    assert recent(web)[1] == [
        "Huber, Bernd",
        "Hoffmann, Klaus",
        "Yilmaz, Murat",
    ]


def test_open_record_heads_its_own_list(web, services):
    """On a record the list already names it, like Anna Berger in D04."""
    ids = create_persons(web, services)
    path = f"/patienten/{ids['Yilmaz']}"
    assert recent(web, path)[1][0] == "Yilmaz, Murat"


def test_entries_lead_to_the_record_and_name_the_birth_date(web, services):
    """Persons of the same name are told apart on pointing (title)."""
    ids = create_persons(web, services)
    web.client.get(f"/patienten/{ids['Berger']}")
    page = web.client.get("/").get_data(as_text=True)
    assert (
        f'<a class="sidebar-recent-link" href="/patienten/{ids["Berger"]}" '
        'title="Berger, Anna, geb. 12.04.1968">Berger, Anna</a>'
    ) in page


def test_each_person_sees_only_her_own_records(web, services):
    """The list stems from her own protocol entries (AE-35)."""
    ids = create_persons(web, services)
    web.client.get(f"/patienten/{ids['Berger']}")
    web.post("/abmelden")
    web.login("laura.weber")
    assert recent(web) == (None, [])
    web.client.get(f"/patienten/{ids['Huber']}/stammdaten")
    web.client.get("/faelligkeiten")
    assert recent(web) == ("Zuletzt geöffnet", ["Huber, Bernd"])


def test_administration_sees_rules_and_accounts_changed_last(web):
    """Without access to records, its objects are rules and accounts."""
    web.login("thomas.brandt")
    assert recent(web) == (None, [])
    web.post("/verwaltung/regeln/3", rule_form(interval_months="96"))
    web.post("/verwaltung/benutzer/neu", NEW_ACCOUNT)
    title, entries = recent(web)
    assert title == "Zuletzt bearbeitet"
    assert entries == ["Konto Anna Meier", "RR-03 Tetanus-Auffrischimpfung"]
    page = web.client.get("/").get_data(as_text=True)
    assert (
        'href="/verwaltung/regeln/3" '
        'title="RR-03 Tetanus-Auffrischimpfung, Recall-Regel"'
    ) in page
    assert 'title="Konto Anna Meier, MFA"' in page


@pytest.mark.parametrize(
    ("username", "path", "failing"),
    [
        (
            "thomas.brandt",
            "/verwaltung/regeln",
            [("rules", "rules"), ("recent", "changes")],
        ),
        (
            "sabine.keller",
            "/faelligkeiten",
            [
                ("recall", "due_list"),
                ("recall", "overdue_count"),
                ("recent", "records"),
            ],
        ),
    ],
)
def test_server_error_page_needs_no_database(
    app, web, services, monkeypatch, username, path, failing
):
    """A failing database must not also break the error page itself."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    web.login(username)

    def fail(*_args, **_kwargs):
        raise OperationalError("SELECT", {}, OSError("disk I/O error"))

    for service, method in failing:
        monkeypatch.setattr(getattr(services, service), method, fail)
    response = web.client.get(path)
    page = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "Interner Fehler" in page
    assert "sidebar-recent" not in page


def test_login_page_has_no_list(client):
    """Without a person there is nothing to list."""
    page = client.get("/anmelden").get_data(as_text=True)
    assert "sidebar-recent" not in page


def test_first_distinct_keeps_the_order():
    """Repeated openings count once, at their latest position."""
    assert first_distinct([3, 3, 1, 3, 2, 4], 3) == [3, 1, 2]
    assert first_distinct([], 3) == []
    assert first_distinct([5, 5], 3) == [5]
