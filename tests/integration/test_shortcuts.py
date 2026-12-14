"""Tests of the keyboard shortcuts of the navigation (Ä-05, AE-38, D16).

What the browser does on a key press cannot be tested here; the test in
docs/nachweise/tastenkuerzel.md covers it with real key presses. These
tests secure what the script relies on: the attributes of the areas,
written only while the person keeps the shortcuts on, and the switch.
"""

from sqlalchemy import select

from praxisrecall.persistence.models import UserAccount
from praxisrecall.web.context import EXTENSION_KEY
from tests.integration.test_auth import INITIAL, create_user


def version_of(app, username: str) -> int:
    """Return the version counter of an account."""
    database = app.extensions[EXTENSION_KEY].database
    with database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount.version).where(UserAccount.username == username)
        )


def test_navigation_shows_the_keys_of_the_areas(web):
    """Each area names its key for screen readers and on screen."""
    web.login("sabine.keller")
    page = web.client.get("/").get_data(as_text=True)
    assert 'href="/kalender" aria-keyshortcuts="K" data-shortcut="k">' in page
    assert '<span class="nav-key" aria-hidden="true">K</span>' in page
    assert page.count('class="nav-key"') == 4
    assert 'href="/tastenkuerzel">Tastenkürzel</a>' in page


def test_administration_opens_the_backup_with_d(web):
    """The backup (D14) has a key of its own (Ä-05)."""
    web.login("thomas.brandt")
    page = web.client.get("/verwaltung/datensicherung").get_data(as_text=True)
    assert (
        'href="/verwaltung/datensicherung" aria-current="page"'
        ' aria-keyshortcuts="D" data-shortcut="d">'
    ) in page
    assert page.count('class="nav-key"') == 5


def test_shortcuts_can_be_switched_off_and_on(web):
    """Switched off, no area carries a key; switched on, all do again."""
    web.login("laura.weber")
    page = web.client.get("/tastenkuerzel").get_data(as_text=True)
    assert "Die Tastenkürzel sind <strong>eingeschaltet</strong>." in page
    assert '<dt><kbd class="kbd">F</kbd></dt>' in page
    assert "<dd>Fälligkeiten</dd>" in page
    response = web.post("/tastenkuerzel", {"enabled": "0"})
    assert response.headers["Location"].endswith("/tastenkuerzel")
    page = web.client.get("/tastenkuerzel").get_data(as_text=True)
    assert "Die Tastenkürzel sind ausgeschaltet." in page
    assert "Die Tastenkürzel sind <strong>ausgeschaltet</strong>." in page
    assert "data-shortcut" not in page
    assert "aria-keyshortcuts" not in page
    assert 'class="nav-key"' not in page
    assert '<dt><kbd class="kbd">F</kbd></dt>' in page
    web.post("/tastenkuerzel", {"enabled": "1"})
    page = web.client.get("/").get_data(as_text=True)
    assert page.count("data-shortcut=") == 4


def test_setting_belongs_to_the_account(web):
    """It follows the person to every workstation, others keep theirs."""
    web.login("sabine.keller")
    web.post("/tastenkuerzel", {"enabled": "0"})
    web.post("/abmelden")
    web.login("laura.weber")
    assert "data-shortcut" in web.client.get("/").get_data(as_text=True)
    web.post("/abmelden")
    web.login("sabine.keller")
    assert "data-shortcut" not in web.client.get("/").get_data(as_text=True)


def test_switch_keeps_the_version_of_the_account(web, app):
    """A form of the user administration opened meanwhile stays valid."""
    before = version_of(app, "sabine.keller")
    web.login("sabine.keller")
    web.post("/tastenkuerzel", {"enabled": "0"})
    assert version_of(app, "sabine.keller") == before


def test_switch_needs_a_known_value_and_the_token(web):
    """Other values are rejected, as is a foreign page (CSRF, AE-10)."""
    web.login("sabine.keller")
    assert web.post("/tastenkuerzel", {"enabled": "aus"}).status_code == 400
    foreign = web.client.post("/tastenkuerzel", data={"enabled": "0"})
    assert foreign.status_code == 400
    assert "data-shortcut" in web.client.get("/").get_data(as_text=True)


def test_initial_password_comes_first(web, app):
    """During the forced password change the page is not reachable."""
    create_user(app)
    web.login("neu", INITIAL)
    response = web.client.get("/tastenkuerzel")
    assert response.headers["Location"].endswith("/passwort")
