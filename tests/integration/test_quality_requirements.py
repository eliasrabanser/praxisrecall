"""Tests of quality requirements across the user stories (NFA-06, 11, 18)."""

import re
import threading

from sqlalchemy import func, select

from praxisrecall.persistence.models import (
    Patient,
    RecallRule,
    UserAccount,
    Vaccination,
)
from tests.conftest import WebSession

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}
JONAS = {
    **ANNA,
    "first_name": "Jonas",
    "last_name": "Krüger",
    "birth_date": "05.01.1992",
    "sex": "male",
    "insurance_number": "B123456789",
}
NEUTRAL = "Anmeldung nicht möglich. Bitte Eingaben prüfen."
SCRIPT = '<script>alert("xss")</script>'
ATTRIBUTE = '" autofocus onfocus="alert(1)'


def text(web, url, **query):
    """Return a page as text."""
    return web.client.get(url, query_string=query or None).get_data(
        as_text=True
    )


def links(html: str) -> list[str]:
    """Return the addresses of all links of a page."""
    return [
        href.replace("&amp;", "&")
        for href in re.findall(r'href="([^"]+)"', html)
    ]


def scalar(services, query):
    """Return the single result of a query."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(query)


def record_of_anna(web, services, username="sabine.keller"):
    """Log in, create Anna Berger and return the address of her record."""
    web.login(username)
    web.post("/patienten/neu", ANNA)
    return f"/patienten/{scalar(services, select(Patient.id))}"


# NFA-06: protection against injection and cross-site scripting.


def test_entered_markup_is_shown_as_text(web, services):
    """Script code in a result appears as text, not as code (XSS)."""
    url = record_of_anna(web, services)
    response = web.post(
        f"{url}/vorsorge/neu",
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "02.12.2023",
            "result": SCRIPT,
        },
    )
    assert response.status_code == 302
    for page in (text(web, f"{url}/vorsorge"), text(web, f"{url}/historie")):
        assert SCRIPT not in page
        assert "&lt;script&gt;alert(" in page


def test_quotes_cannot_leave_a_form_field(web, services):
    """Quotes in a stored value add no attributes to a field (XSS)."""
    url = record_of_anna(web, services)
    doctor = scalar(
        services,
        select(UserAccount.id).where(UserAccount.username == "sabine.keller"),
    )
    response = web.post(
        f"{url}/impfungen/neu",
        {
            "measure_code": "IMPF_TETANUS",
            "vaccine": ATTRIBUTE,
            "performed_on": "12.03.2025",
            "batch_number": "AB1234",
            "vaccinated_by": str(doctor),
            "external_source": "",
        },
    )
    assert response.status_code == 302
    entry = scalar(services, select(Vaccination.id))
    form = text(web, f"{url}/impfungen/{entry}")
    assert ATTRIBUTE not in form
    assert "&#34; autofocus onfocus=&#34;alert(1)" in form


def test_sql_in_the_search_finds_and_changes_nothing(web, services):
    """Search terms are data, not SQL, and no wildcards (injection)."""
    record_of_anna(web, services)
    for term in ("' OR '1'='1", "%", "x'); DROP TABLE patient; --"):
        response = web.client.get("/patienten/", query_string={"q": term})
        assert response.status_code == 200
        assert "Berger, Anna" not in response.get_data(as_text=True)
    assert scalar(services, select(func.count(Patient.id))) == 1
    assert "Berger, Anna" in text(web, "/patienten/", q="anna")


def test_sql_in_the_login_is_rejected_neutrally(web):
    """Login data are compared as values, never as SQL (injection)."""
    for username, password in (
        ("sabine.keller' --", "egal"),
        ("' OR '1'='1", "' OR '1'='1"),
    ):
        response = web.login(username, password)
        assert NEUTRAL in response.get_data(as_text=True)
    assert web.client.get("/").status_code == 302


# NFA-11: core tasks within three interactions from the start page.


def test_core_tasks_take_at_most_three_interactions(web, services):
    """Search, due list and booking dialog are close to the start page."""
    record_of_anna(web, services, "laura.weber")
    start = text(web, "/")
    assert 'action="/patienten/"' in start
    assert 'name="q"' in start
    # Patient search: submit the quick search (1 interaction).
    assert "Berger, Anna" in text(web, "/patienten/", q="Berger")
    # Due list: one link of the navigation (1 interaction).
    assert "/faelligkeiten" in links(start)
    assert web.client.get("/faelligkeiten").status_code == 200
    # Booking: "Kalender" in the navigation, then "Termin anlegen" (2).
    calendar = text(web, "/kalender")
    assert "/kalender" in links(start)
    booking = next(
        link
        for link in links(calendar)
        if link.startswith("/kalender/termin/neu")
    )
    dialog = text(web, booking)
    assert "Termin anlegen" in dialog
    assert 'name="patient_suche"' in dialog


# NFA-18: at least three sessions work at the same time.


def rule_form(**changes):
    """Return the form values of RR-03 as delivered."""
    return {
        "name": "Tetanus-Auffrischimpfung",
        "measure_code": "IMPF_TETANUS",
        "min_age": "18",
        "max_age": "",
        "sex": "",
        "icd10_prefix": "",
        "interval_months": "120",
        "appointment_kind": "vaccination",
        "active": "1",
        "version": "1",
        **changes,
    }


def test_three_sessions_work_at_the_same_time(app, services):
    """Three workstations save at the same moment; nothing is lost."""
    work = {
        "sabine.keller": ("/patienten/neu", ANNA),
        "laura.weber": ("/patienten/neu", JONAS),
        "thomas.brandt": (
            "/verwaltung/regeln/3",
            rule_form(interval_months="60"),
        ),
    }
    sessions = {}
    for username in work:
        sessions[username] = WebSession(app.test_client())
        sessions[username].login(username)
    barrier = threading.Barrier(len(work))
    results = {}

    def save(username):
        session = sessions[username]
        session.token()
        barrier.wait()
        url, form = work[username]
        results[username] = session.post(url, form).status_code

    threads = [threading.Thread(target=save, args=(name,)) for name in work]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == {
        "sabine.keller": 302,
        "laura.weber": 302,
        "thomas.brandt": 302,
    }
    assert scalar(services, select(func.count(Patient.id))) == 2
    interval = select(RecallRule.interval_months).where(RecallRule.id == 3)
    assert scalar(services, interval) == 60
