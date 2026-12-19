"""Tests of the user administration (US-17, dialog D11, GR-25)."""

import json

import pytest
from sqlalchemy import select, text

from praxisrecall.persistence.models import ChangeRecord, UserAccount
from tests.integration.test_conflicts import comparison

NEW_ACCOUNT = {
    "title": "",
    "first_name": "Anna",
    "last_name": "Meier",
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


def account_by_id(services, user_id):
    """Load a stored account by primary key."""
    with services.database.unit_of_work() as uow:
        return uow.session.get(UserAccount, user_id)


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
        "title": stored.title or "",
        "first_name": stored.first_name,
        "last_name": stored.last_name,
        "role": stored.role.value,
        "active": "1",
        "version": str(stored.version),
    }
    form.update(fields)
    form = {key: value for key, value in form.items() if value is not None}
    return web.post(f"/verwaltung/benutzer/{stored.id}", form)


def test_administration_sees_all_accounts(web):
    """The list shows all accounts with role and status (D11)."""
    web.login("thomas.brandt")
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    for name in ("Dr. Sabine Keller", "Laura Weber", "Thomas Brandt"):
        assert name in page
    assert "Testzugang" in page
    assert ">Aktiv<" in page


def test_medical_roles_cannot_open_user_administration(web):
    """Doctors and medical assistants have no access (table 7)."""
    for username in ("sabine.keller", "laura.weber"):
        web.login(username)
        assert web.client.get("/verwaltung/benutzer").status_code == 403
        web.post("/abmelden")


def test_new_account_must_change_initial_password(web, services):
    """A new account logs in once with the initial password (US-17)."""
    web.login("thomas.brandt")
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
    web.login("thomas.brandt")
    page = web.post(
        "/verwaltung/benutzer/neu",
        {
            "title": "Prof.",
            "first_name": "",
            "last_name": "K3ller",
            "role": "",
            "initial_password": "kurz",
        },
    ).get_data(as_text=True)
    assert "Bitte einen Titel aus der Liste wählen." in page
    assert "Bitte dieses Feld ausfüllen." in page
    assert "Bitte einen gültigen Namen eingeben." in page
    assert "Bitte eine Rolle auswählen." in page
    assert "mindestens 12 Zeichen" in page


def test_form_asks_for_title_first_and_last_name(web):
    """Title is optional, first and last name are required (Ä-28)."""
    web.login("thomas.brandt")
    page = web.client.get("/verwaltung/benutzer/neu").get_data(as_text=True)
    assert '<option value="">Keine Angabe</option>' in page
    assert '<option value="Dr.">Dr.</option>' in page
    for field in ("first_name", "last_name"):
        assert f'name="{field}"' in page
    assert 'name="username"' not in page


def test_user_name_is_first_and_last_name(web, services):
    """The user name is vorname.nachname without umlauts (Ä-28)."""
    web.login("thomas.brandt")
    response = web.post(
        "/verwaltung/benutzer/neu",
        {
            **NEW_ACCOUNT,
            "title": "Dr.",
            "first_name": "Jürgen",
            "last_name": "Weiß-Öztürk",
            "role": "doctor",
        },
    )
    assert response.status_code == 302
    created = account(services, "juergen.weiss-oeztuerk")
    assert created.display_name == "Dr. Jürgen Weiß-Öztürk"
    assert (created.title, created.first_name) == ("Dr.", "Jürgen")
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    assert "Benutzername: juergen.weiss-oeztuerk" in page
    web.post("/abmelden")
    login = web.login("Jürgen.Weiß-Öztürk", "Initial-Passwort-1")
    assert login.status_code == 302


def test_same_name_gets_a_numbered_user_name(web, services):
    """A second Laura Weber logs in as laura.weber2 (Ä-28)."""
    web.login("thomas.brandt")
    web.post(
        "/verwaltung/benutzer/neu",
        {**NEW_ACCOUNT, "first_name": "Laura", "last_name": "Weber"},
    )
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    assert "Benutzername: laura.weber2" in page
    assert account(services, "laura.weber2").display_name == "Laura Weber"


def test_change_of_name_and_role_is_recorded(web, services):
    """Changes are saved and recorded; the user name follows (Ä-28)."""
    web.login("thomas.brandt")
    weber = account(services, "laura.weber")
    response = edit(web, weber, last_name="Weber-Schulz", role="doctor")
    assert response.status_code == 302
    page = web.client.get("/verwaltung/benutzer").get_data(as_text=True)
    assert "Der Benutzername lautet jetzt laura.weber-schulz." in page
    record = changes(services, weber.id)[-1]
    old, new = json.loads(record.old_content), json.loads(record.new_content)
    assert (old["role"], new["role"]) == ("medical_assistant", "doctor")
    assert (old["username"], new["username"]) == (
        "laura.weber",
        "laura.weber-schulz",
    )
    changed = account_by_id(services, weber.id)
    assert changed.display_name == "Laura Weber-Schulz"
    web.post("/abmelden")
    assert web.login("laura.weber-schulz").status_code == 302


def test_unchanged_name_keeps_a_numbered_user_name(web, services):
    """Saving other fields keeps laura.weber2 as it is."""
    web.login("thomas.brandt")
    web.post(
        "/verwaltung/benutzer/neu",
        {**NEW_ACCOUNT, "first_name": "Laura", "last_name": "Weber"},
    )
    second = account(services, "laura.weber2")
    edit(web, second, role="doctor")
    assert account_by_id(services, second.id).username == "laura.weber2"


def test_deactivated_account_cannot_log_in(web, services):
    """Deactivated accounts are rejected at login (US-17)."""
    web.login("thomas.brandt")
    edit(web, account(services, "laura.weber"), active=None)
    web.post("/abmelden")
    assert NEUTRAL in web.login("laura.weber").get_data(as_text=True)


def test_deactivation_ends_a_running_session(app, web, services):
    """A deactivated person is logged out with the next request."""
    other = type(web)(app.test_client())
    other.login("laura.weber")
    web.login("thomas.brandt")
    edit(web, account(services, "laura.weber"), active=None)
    assert other.client.get("/").status_code == 302


def test_last_administrator_cannot_be_deactivated(web, services):
    """The last active administrator stays active (GR-25)."""
    web.login("thomas.brandt")
    page = edit(web, account(services, "thomas.brandt"), active=None)
    assert LAST_ADMIN in page.get_data(as_text=True)
    assert account(services, "thomas.brandt").active


def test_last_administrator_keeps_the_role(web, services):
    """The last administrator cannot lose the role (GR-25)."""
    web.login("thomas.brandt")
    page = edit(web, account(services, "thomas.brandt"), role="doctor")
    assert LAST_ADMIN in page.get_data(as_text=True)


def test_administrator_may_leave_when_another_remains(web, services):
    """With a second administrator the first may be deactivated."""
    web.login("thomas.brandt")
    web.post(
        "/verwaltung/benutzer/neu",
        {**NEW_ACCOUNT, "last_name": "Admin", "role": "administration"},
    )
    response = edit(web, account(services, "thomas.brandt"), active=None)
    assert response.status_code == 302
    assert web.client.get("/").status_code == 302


def test_outdated_form_is_rejected(web, services):
    """A form opened before another change is not saved (GR-08)."""
    web.login("thomas.brandt")
    opened = account(services, "laura.weber")
    edit(web, opened, last_name="Weber-Schulz")
    response = edit(web, opened, last_name="Wagner", role="doctor")
    page = response.get_data(as_text=True)
    assert "zwischenzeitlich von einer anderen Person geändert" in page
    assert comparison(response) == [
        ("Nachname", "Weber-Schulz", "Wagner"),
        ("Rolle", "MFA", "Ärzt:in"),
    ]
    assert "data-unsaved-warning data-unsaved>" in page
    assert account_by_id(services, opened.id).last_name == "Weber-Schulz"


def test_password_reset_requires_change_and_lifts_lock(web, services):
    """A new initial password ends a lock and must be changed."""
    for _ in range(5):
        web.login("laura.weber", "falsches-Passwort")
    web.login("thomas.brandt")
    weber = account(services, "laura.weber")
    response = web.post(
        f"/verwaltung/benutzer/{weber.id}/passwort",
        {"initial_password": "Neues-Initial-1"},
    )
    assert response.status_code == 302
    web.post("/abmelden")
    assert web.login("laura.weber", "Neues-Initial-1").status_code == 302
    assert web.client.get("/").headers["Location"].endswith("/passwort")


def test_short_initial_password_is_rejected(web, services):
    """A new initial password follows the password rules (D11)."""
    web.login("thomas.brandt")
    weber = account(services, "laura.weber")
    page = web.post(
        f"/verwaltung/benutzer/{weber.id}/passwort",
        {"initial_password": "kurz"},
    ).get_data(as_text=True)
    assert "mindestens 12 Zeichen" in page


def test_unknown_account_is_not_found(web):
    """Unknown accounts lead to the German error page."""
    web.login("thomas.brandt")
    assert web.client.get("/verwaltung/benutzer/9999").status_code == 404


def test_accounts_cannot_be_deleted(app):
    """No route deletes an account (US-17, GR-25)."""
    for rule in app.url_map.iter_rules():
        assert "DELETE" not in rule.methods
        assert "loesch" not in rule.rule


def test_change_history_is_immutable(web, services):
    """Change records can neither be changed nor deleted (GR-26)."""
    web.login("thomas.brandt")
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
    lock(web, "laura.weber")
    web.login("thomas.brandt")
    weber = account(services, "laura.weber")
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
    assert web.login("laura.weber").status_code == 302


def test_unlocking_an_open_account_changes_nothing(web, services):
    """Unlocking an account without lock records no change."""
    web.login("thomas.brandt")
    keller = account(services, "sabine.keller")
    before = len(changes(services, keller.id))
    response = web.post(f"/verwaltung/benutzer/{keller.id}/entsperren")
    assert response.status_code == 302
    assert len(changes(services, keller.id)) == before


def test_medical_roles_cannot_unlock(web, services):
    """Only the administration lifts locks (table 7)."""
    lock(web, "laura.weber")
    web.login("sabine.keller")
    weber = account(services, "laura.weber")
    response = web.post(f"/verwaltung/benutzer/{weber.id}/entsperren")
    assert response.status_code == 403
