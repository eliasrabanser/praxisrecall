"""Tests of login, sessions and passwords (US-01, US-17, NFA-01/05/06)."""

import pytest
from sqlalchemy import select, text

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import AccessLogEntry, UserAccount
from praxisrecall.services.account_service import TEST_PASSWORD
from praxisrecall.services.passwords import hash_password
from praxisrecall.web.context import EXTENSION_KEY

NEUTRAL = "Anmeldung nicht möglich. Bitte Eingaben prüfen."
INITIAL = "Initial-Passwort-1"


def alert_of(response):
    """Return the text of the error message on a page."""
    page = response.get_data(as_text=True)
    return page.split('role="alert">')[1].split("</p>")[0]


def services_of(app):
    """Return the services of the application."""
    return app.extensions[EXTENSION_KEY]


def recorded_actions(app):
    """Return the actions of the access protocol in order."""
    with services_of(app).database.unit_of_work() as uow:
        entries = uow.session.scalars(
            select(AccessLogEntry).order_by(AccessLogEntry.id)
        )
        return [entry.action for entry in entries]


def create_user(app, username="neu", active=True):
    """Create an account with initial password, as US-17 does later."""
    with services_of(app).database.unit_of_work(write=True) as uow:
        uow.session.add(
            UserAccount(
                username=username,
                first_name="Neue",
                last_name="Kollegin",
                display_name="Neue Kollegin",
                role=Role.MEDICAL_ASSISTANT,
                active=active,
                password_hash=hash_password(INITIAL),
                must_change_password=True,
                is_test_account=False,
                failed_attempts=0,
                locked_until=None,
                created_at=services_of(app).clock(),
            )
        )


def test_login_page_is_german_and_protected_by_token(client):
    """The login dialog is German and carries a CSRF token (D01)."""
    page = client.get("/anmelden").get_data(as_text=True)
    assert "Anmeldung" in page
    assert 'name="csrf_token"' in page


def test_pages_require_login(client):
    """Without login every page leads to the login dialog."""
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/anmelden")


def test_doctor_sees_role_start_page(web):
    """After login the role-dependent start page appears (US-01)."""
    assert web.login().headers["Location"].endswith("/")
    page = web.client.get("/").get_data(as_text=True)
    assert "Heute" in page
    assert "Dr. Sabine Keller" in page
    assert "Ärzt:in" in page
    assert "1. Dezember 2026" in page


def test_administration_sees_administration_start_page(web):
    """The administration starts with its functions (D02)."""
    web.login("thomas.brandt")
    page = web.client.get("/").get_data(as_text=True)
    assert "Verwaltung" in page
    assert "Systemstatus" in page


def test_wrong_password_and_unknown_user_get_same_message(web):
    """Failed logins do not reveal which input was wrong (US-01)."""
    wrong_password = web.login(password="falsches-Passwort")
    unknown_user = web.login(username="unbekannt")
    for response in (wrong_password, unknown_user):
        assert response.status_code == 200
        assert NEUTRAL in response.get_data(as_text=True)


def test_empty_fields_get_neutral_message(web):
    """Missing user name or password lead to the message of D01."""
    response = web.login(username="", password="")
    assert NEUTRAL in response.get_data(as_text=True)


def test_account_is_locked_for_15_minutes_after_5_failures(web, clock, app):
    """Five failed attempts lock the account for 15 minutes (NFA-05)."""
    for _ in range(5):
        web.login(password="falsches-Passwort")
    assert NEUTRAL in web.login().get_data(as_text=True)
    clock.advance(minutes=14)
    assert NEUTRAL in web.login().get_data(as_text=True)
    clock.advance(minutes=1)
    assert web.login().status_code == 302
    assert AccessAction.ACCOUNT_LOCKED in recorded_actions(app)


def test_lock_shows_the_neutral_message(web):
    """A lock gives no hint about the account (US-01, AE-16)."""
    for _ in range(5):
        locked = web.login("sabine.keller", "falsches-Passwort")
        unknown = web.login("unbekannt", "falsches-Passwort")
    assert alert_of(locked) == NEUTRAL
    assert alert_of(unknown) == NEUTRAL


def test_login_page_explains_the_lock_rule(client):
    """The login dialog names the lock rule for everybody (AE-16)."""
    page = client.get("/anmelden").get_data(as_text=True)
    assert "Nach fünf Fehlversuchen" in page


def test_successful_login_resets_failed_attempts(web, app):
    """Failed attempts only count until the next successful login."""
    for _ in range(4):
        web.login(password="falsches-Passwort")
    web.login()
    with services_of(app).database.unit_of_work() as uow:
        account = uow.session.scalar(
            select(UserAccount).where(UserAccount.username == "sabine.keller")
        )
    assert account.failed_attempts == 0


def test_deactivated_account_cannot_log_in(web, app):
    """Deactivated accounts are rejected like a wrong password."""
    create_user(app, active=False)
    response = web.login("neu", INITIAL)
    assert NEUTRAL in response.get_data(as_text=True)


def test_session_ends_after_15_minutes_without_activity(web, clock, app):
    """An inactive session ends and the protocol records it (NFA-05)."""
    web.login()
    clock.advance(minutes=15)
    response = web.client.get("/", follow_redirects=True)
    assert "Sitzung wurde nach 15 Minuten" in response.get_data(as_text=True)
    assert AccessAction.SESSION_EXPIRED in recorded_actions(app)


def test_activity_keeps_the_session_alive(web, clock):
    """Each request within 15 minutes extends the session."""
    web.login()
    for _ in range(3):
        clock.advance(minutes=14)
        assert web.client.get("/").status_code == 200


def test_new_account_must_change_initial_password(web, app):
    """The initial password must be changed at first login (US-17)."""
    create_user(app)
    web.login("neu", INITIAL)
    assert web.client.get("/").headers["Location"].endswith("/passwort")
    short = web.post(
        "/passwort",
        {
            "current_password": INITIAL,
            "new_password": "kurz",
            "repeat_password": "kurz",
        },
    )
    assert "mindestens 12 Zeichen" in short.get_data(as_text=True)
    mismatch = web.post(
        "/passwort",
        {
            "current_password": INITIAL,
            "new_password": "Neues-Passwort-1",
            "repeat_password": "Neues-Passwort-2",
        },
    )
    assert "stimmen nicht überein" in mismatch.get_data(as_text=True)
    done = web.post(
        "/passwort",
        {
            "current_password": INITIAL,
            "new_password": "Neues-Passwort-1",
            "repeat_password": "Neues-Passwort-1",
        },
    )
    assert done.headers["Location"].endswith("/")
    assert web.client.get("/").status_code == 200
    web.post("/abmelden")
    assert NEUTRAL in web.login("neu", INITIAL).get_data(as_text=True)
    assert web.login("neu", "Neues-Passwort-1").status_code == 302


def test_test_accounts_need_not_change_password(web):
    """Test accounts are exempt from the password change (US-17)."""
    web.login("laura.weber")
    assert web.client.get("/").status_code == 200


def test_passwords_are_stored_as_salted_hashes(app):
    """The database contains no password in plain text (NFA-01)."""
    with services_of(app).database.unit_of_work() as uow:
        hashes = uow.session.scalars(select(UserAccount.password_hash)).all()
    assert hashes
    for stored in hashes:
        assert stored.startswith("scrypt:")
        assert TEST_PASSWORD not in stored


def test_logout_ends_the_session(web, app):
    """After logout every page requires a new login."""
    web.login()
    assert web.post("/abmelden").headers["Location"].endswith("/anmelden")
    assert web.client.get("/").status_code == 302
    assert recorded_actions(app)[-1] == AccessAction.LOGOUT


def test_logout_only_by_form(web):
    """Logging out requires a form with token, not a plain link."""
    web.login()
    assert web.client.get("/abmelden").status_code == 405


def test_request_without_token_is_rejected(client):
    """Changing requests without CSRF token are rejected (NFA-06)."""
    client.get("/anmelden")
    response = client.post(
        "/anmelden",
        data={"username": "sabine.keller", "password": TEST_PASSWORD},
    )
    assert response.status_code == 400
    assert "nicht bestätigt" in response.get_data(as_text=True)


def test_request_with_wrong_token_is_rejected(web):
    """A foreign token does not help an attacker (NFA-06)."""
    response = web.post(
        "/anmelden",
        {"csrf_token": "fremd", "username": "sabine.keller", "password": "x"},
    )
    assert response.status_code == 400


def test_login_renews_the_token(web):
    """A login issues a new token (protection against fixation)."""
    before = web.token()
    web.login()
    assert web.token() != before


@pytest.mark.parametrize(
    "statement",
    ["UPDATE access_log SET action = 'logout'", "DELETE FROM access_log"],
)
def test_access_protocol_is_immutable(web, app, statement):
    """Protocol entries can neither be changed nor deleted (GR-26)."""
    web.login()
    with pytest.raises(Exception, match="unveränderlich"):
        with services_of(app).database.unit_of_work(write=True) as uow:
            uow.session.execute(text(statement))
