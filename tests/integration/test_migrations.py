"""Tests of the update of databases of earlier versions (NFA-24, AE-31)."""

import sqlite3

from sqlalchemy import select

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import ChangeRecord, UserAccount
from praxisrecall.services.passwords import shared_hash
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY
from tests.conftest import FakeClock, WebSession

PASSWORD = "PraxisRecall-Test"  # noqa: S105
#: Accounts of schema version 8: user name, single name field and role.
#: The first two swap their user names in the update.
FORMER_ACCOUNTS = (
    ("laura.weber", "Thomas Brandt", "administration"),
    ("thomas.brandt", "Laura Weber", "medical_assistant"),
    ("keller", "Dr. Sabine Keller", "doctor"),
    ("lweber", "Laura Weber", "medical_assistant"),
)


def former_database(settings: Settings) -> None:
    """Create a database as schema version 8 stored it."""
    settings.data_dir.mkdir(parents=True)
    database = Database(settings.database_path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(settings.database_path)
    with connection:
        for column in ("title", "first_name", "last_name"):
            connection.execute(
                f"ALTER TABLE user_account DROP COLUMN {column}"
            )
        connection.executemany(
            "INSERT INTO user_account (username, display_name, role, active,"
            " password_hash, must_change_password, is_test_account,"
            " failed_attempts, locked_until, created_at, version)"
            " VALUES (?, ?, ?, 1, ?, 0, 1, 0, NULL,"
            " '2026-11-30 10:00:00.000000', 1)",
            [
                (username, name, role, shared_hash(PASSWORD))
                for username, name, role in FORMER_ACCOUNTS
            ],
        )
    connection.close()


def started(settings: Settings):
    """Start the application on the data directory."""
    return create_app(settings, clock=FakeClock())


def accounts_of(app) -> dict[str, UserAccount]:
    """Return the stored accounts by user name."""
    database = app.extensions[EXTENSION_KEY].database
    with database.unit_of_work() as uow:
        stored = uow.session.scalars(select(UserAccount)).all()
    return {account.username: account for account in stored}


def test_update_splits_names_and_keeps_the_accounts(tmp_path):
    """Accounts of version 8 get title, names and vorname.nachname."""
    settings = Settings(data_dir=tmp_path / "daten", open_browser=False)
    former_database(settings)
    app = started(settings)
    accounts = accounts_of(app)
    assert set(accounts) == {
        "thomas.brandt",
        "laura.weber",
        "sabine.keller",
        "laura.weber2",
    }
    keller = accounts["sabine.keller"]
    assert (keller.title, keller.first_name, keller.last_name) == (
        "Dr.",
        "Sabine",
        "Keller",
    )
    assert keller.display_name == "Dr. Sabine Keller"
    assert accounts["laura.weber"].role.value == "medical_assistant"
    assert accounts["thomas.brandt"].role.value == "administration"
    web = WebSession(app.test_client())
    assert web.login("sabine.keller", PASSWORD).status_code == 302
    app.extensions[EXTENSION_KEY].database.dispose()


def test_update_runs_only_once(tmp_path):
    """A second start leaves updated accounts and their names alone."""
    settings = Settings(data_dir=tmp_path / "daten", open_browser=False)
    former_database(settings)
    first = started(settings)
    updated = set(accounts_of(first))
    first.extensions[EXTENSION_KEY].database.dispose()
    second = started(settings)
    assert set(accounts_of(second)) == updated
    database = second.extensions[EXTENSION_KEY].database
    with database.unit_of_work() as uow:
        assert uow.session.scalars(select(ChangeRecord)).all() == []
    database.dispose()


def test_new_database_needs_no_update(tmp_path):
    """A new installation has all columns from the start."""
    settings = Settings(data_dir=tmp_path / "daten", open_browser=False)
    app = started(settings)
    database = app.extensions[EXTENSION_KEY].database
    assert database.upgrade_schema() == []
    assert "sabine.keller" in accounts_of(app)
    database.dispose()
