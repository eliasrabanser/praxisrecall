"""Tests of the user administration (US-17, dialog D11, GR-25)."""

import json

import pytest
from sqlalchemy import select, text

from praxisrecall.persistence.models import ChangeRecord, UserAccount

NEW_ACCOUNT = {
    "username": "Anna.Meier",
    "display_name": "Anna Meier",
    "role": "medical_assistant",
    "initial_password": "Initial-Passwort-1",
}
NEUTRAL = "Anmeldung nicht möglich. Bitte Eingaben prüfen."
LAST_ADMIN = "Mindestens ein aktives Konto mit der Rolle Administration"


def lock(web, username):
    """Lock an account with five failed logins."""
    for _ in range(5):
        web.login(username, "falsches-Passwort")


def account(services, username):
    """Load a stored account by user name."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount).where(UserAccount.username == username)
        )


def changes(services, user_id):
    """Return the change records of an account in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(ChangeRecord)
            .where(ChangeRecord.entity_id == user_id)
            .order_by(ChangeRecord.id)
        ).all()


def edit(web, stored, **fields):
    """Send the edit form of an account with its current version."""
    form = {
        "display_name": stored.display_name,
        "role": stored.role.value,
        "active": "1",
        "version": str(stored.version),
    }
    form.update(fields)
    form = {key: value for key, value in form.items() if value is not None}
    return web.post(f"/verwaltung/benutzer/{stored.id}", form)


def test_administration_sees_all_accounts(web):
    """The list shows all accounts with role and status (D11)."""
    web.login("brandt")
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    for name in ("Dr. Sabine Keller", "Laura Weber", "Thomas Brandt"):
        assert name in page
    assert "Testzugang" in page
    assert ">Aktiv<" in page


def test_medical_roles_cannot_open_user_administration(web):
    """Doctors and medical assistants have no access (table 7)."""
    for username in ("keller", "weber"):
        web.login(username)
        assert web.client.get("/verwaltung/benutzer").status_code == 403
        web.post("/abmelden")


def test_new_account_must_change_initial_password(web, services):
    """A new account logs in once with the initial password (US-17)."""
    web.login("brandt")
    response = web.post("/verwaltung/benutzer/neu", NEW_ACCOUNT)
    assert response.headers["Location"].endswith("/verwaltung/benutzer")
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    assert "anna.meier" in page
    assert "Passwortwechsel offen" in page
    web.post("/abmelden")
    assert web.login("anna.meier", "Initial-Passwort-1").status_code == 302
    assert web.client.get("/").headers["Location"].endswith("/passwort")
    record = changes(services, account(services, "anna.meier").id)[0]
    assert record.old_content is None
    assert json.loads(record.new_content)["role"] == "medical_assistant"
    assert "Initial-Passwort-1" not in record.new_content
    assert "scrypt" not in record.new_content


def test_invalid_account_shows_messages_per_field(web):
    """Invalid inputs are reported below the fields (NFA-12)."""
    web.login("brandt")
    page = web.post(
        "/verwaltung/benutzer/neu",
        {
            "username": "a",
            "display_name": "",
            "role": "",
            "initial_password": "kurz",
        },
    ).get_data(as_text=True)
    assert "Bitte 3 bis 60 Zeichen eingeben" in page
    assert "Bitte dieses Feld ausfüllen." in page
    assert "Bitte eine Rolle auswählen." in page
    assert "mindestens 12 Zeichen" in page


def test_user_names_are_unique(web):
    """A user name can only be used once."""
    web.login("brandt")
    page = web.post(
        "/verwaltung/benutzer/neu", {**NEW_ACCOUNT, "username": " Keller "}
    ).get_data(as_text=True)
    assert "Dieser Benutzername ist bereits vergeben." in page


def test_change_of_name_and_role_is_recorded(web, services):
    """Changes are saved and recorded with old and new content."""
    web.login("brandt")
    weber = account(services, "weber")
    response = edit(
        web, weber, display_name="Laura Weber-Schulz", role="doctor"
    )
    assert response.status_code == 302
    record = changes(services, weber.id)[-1]
    assert json.loads(record.old_content)["role"] == "medical_assistant"
    assert json.loads(record.new_content)["role"] == "doctor"
    assert account(services, "weber").display_name == "Laura Weber-Schulz"


def test_deactivated_account_cannot_log_in(web, services):
    """Deactivated accounts are rejected at login (US-17)."""
    web.login("brandt")
    edit(web, account(services, "weber"), active=None)
    web.post("/abmelden")
    assert NEUTRAL in web.login("weber").get_data(as_text=True)


def test_deactivation_ends_a_running_session(app, web, services):
    """A deactivated person is logged out with the next request."""
    other = type(web)(app.test_client())
    other.login("weber")
    web.login("brandt")
    edit(web, account(services, "weber"), active=None)
    assert other.client.get("/").status_code == 302


def test_last_administrator_cannot_be_deactivated(web, services):
    """The last active administrator stays active (GR-25)."""
    web.login("brandt")
    page = edit(web, account(services, "brandt"), active=None)
    assert LAST_ADMIN in page.get_data(as_text=True)
    assert account(services, "brandt").active


def test_last_administrator_keeps_the_role(web, services):
    """The last administrator cannot lose the role (GR-25)."""
    web.login("brandt")
    page = edit(web, account(services, "brandt"), role="doctor")
    assert LAST_ADMIN in page.get_data(as_text=True)


def test_administrator_may_leave_when_another_remains(web, services):
    """With a second administrator the first may be deactivated."""
    web.login("brandt")
    web.post(
        "/verwaltung/benutzer/neu",
        {**NEW_ACCOUNT, "username": "admin2", "role": "administration"},
    )
    response = edit(web, account(services, "brandt"), active=None)
    assert response.status_code == 302
    assert web.client.get("/").status_code == 302


def test_outdated_form_is_rejected(web, services):
    """A form opened before another change is not saved (GR-08)."""
    web.login("brandt")
    opened = account(services, "weber")
    edit(web, opened, display_name="Laura Weber-Schulz")
    page = edit(web, opened, display_name="Laura W.").get_data(as_text=True)
    assert "zwischenzeitlich von einer anderen Person geändert" in page
    assert account(services, "weber").display_name == "Laura Weber-Schulz"


def test_password_reset_requires_change_and_lifts_lock(web, services):
    """A new initial password ends a lock and must be changed."""
    for _ in range(5):
        web.login("weber", "falsches-Passwort")
    web.login("brandt")
    weber = account(services, "weber")
    response = web.post(
        f"/verwaltung/benutzer/{weber.id}/passwort",
        {"initial_password": "Neues-Initial-1"},
    )
    assert response.status_code == 302
    web.post("/abmelden")
    assert web.login("weber", "Neues-Initial-1").status_code == 302
    assert web.client.get("/").headers["Location"].endswith("/passwort")


def test_short_initial_password_is_rejected(web, services):
    """A new initial password follows the password rules (D11)."""
    web.login("brandt")
    weber = account(services, "weber")
    page = web.post(
        f"/verwaltung/benutzer/{weber.id}/passwort",
        {"initial_password": "kurz"},
    ).get_data(as_text=True)
    assert "mindestens 12 Zeichen" in page


def test_unknown_account_is_not_found(web):
    """Unknown accounts lead to the German error page."""
    web.login("brandt")
    assert web.client.get("/verwaltung/benutzer/9999").status_code == 404


def test_accounts_cannot_be_deleted(app):
    """No route deletes an account (US-17, GR-25)."""
    for rule in app.url_map.iter_rules():
        assert "DELETE" not in rule.methods
        assert "loesch" not in rule.rule


def test_change_history_is_immutable(web, services):
    """Change records can neither be changed nor deleted (GR-26)."""
    web.login("brandt")
    web.post("/verwaltung/benutzer/neu", NEW_ACCOUNT)
    for statement in (
        "UPDATE change_record SET entity_id = 0",
        "DELETE FROM change_record",
    ):
        with pytest.raises(Exception, match="unveränderlich"):
            with services.database.unit_of_work(write=True) as uow:
                uow.session.execute(text(statement))


def test_administration_lifts_a_lock(web, services):
    """A locked account can log in at once after unlocking (Ä-03)."""
    lock(web, "weber")
    web.login("brandt")
    weber = account(services, "weber")
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    assert "Sperre aufheben" in page
    edit_page = web.client.get(f"/verwaltung/benutzer/{weber.id}")
    assert "Konto gesperrt" in edit_page.get_data(as_text=True)
    response = web.post(
        f"/verwaltung/benutzer/{weber.id}/entsperren", {"ziel": "liste"}
    )
    assert response.headers["Location"].endswith("/verwaltung/benutzer")
    record = changes(services, weber.id)[-1]
    assert json.loads(record.old_content)["locked_until"] is not None
    assert json.loads(record.new_content)["locked_until"] is None
    web.post("/abmelden")
    assert web.login("weber").status_code == 302


def test_unlocking_an_open_account_changes_nothing(web, services):
    """Unlocking an account without lock records no change."""
    web.login("brandt")
    keller = account(services, "keller")
    before = len(changes(services, keller.id))
    response = web.post(f"/verwaltung/benutzer/{keller.id}/entsperren")
    assert response.status_code == 302
    assert len(changes(services, keller.id)) == before


def test_medical_roles_cannot_unlock(web, services):
    """Only the administration lifts locks (table 7)."""
    lock(web, "weber")
    web.login("keller")
    weber = account(services, "weber")
    response = web.post(f"/verwaltung/benutzer/{weber.id}/entsperren")
    assert response.status_code == 403
