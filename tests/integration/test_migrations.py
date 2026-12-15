"""Tests of the update of databases of earlier versions (NFA-24, AE-31)."""

import sqlite3

from sqlalchemy import select

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    SCHEMA_VERSION,
    ChangeRecord,
    UserAccount,
)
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


def indexes(path) -> set[str]:
    """Return the names of the indexes of a database file."""
    connection = sqlite3.connect(path)
    names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        )
    }
    connection.close()
    return names


def test_update_adds_the_indexes_by_person(tmp_path):
    """Version 10 indexes protocol and history by person (AE-35)."""
    path = tmp_path / "version9.db"
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    connection.execute("DROP INDEX ix_access_log_user")
    connection.execute("DROP INDEX ix_change_record_user")
    connection.close()
    assert not {"ix_access_log_user", "ix_change_record_user"} & indexes(path)
    database = Database(path)
    database.create_schema()
    database.upgrade_schema()
    database.dispose()
    assert {"ix_access_log_user", "ix_change_record_user"} <= indexes(path)


#: Table of hints as schema version 10 created it, without the link to
#: a refusal.
VERSION10_HINTS = """
CREATE TABLE recall_hint (
    id INTEGER NOT NULL,
    patient_id INTEGER NOT NULL,
    rule_id INTEGER NOT NULL,
    kind VARCHAR(40) NOT NULL,
    status VARCHAR(40) NOT NULL,
    due_on DATE,
    reason VARCHAR(300) NOT NULL,
    appointment_id INTEGER,
    created_at DATETIME NOT NULL,
    closed_at DATETIME,
    PRIMARY KEY (id),
    FOREIGN KEY(patient_id) REFERENCES patient (id),
    FOREIGN KEY(rule_id) REFERENCES recall_rule (id),
    FOREIGN KEY(appointment_id) REFERENCES appointment (id)
)
"""


def test_update_adds_refusals_and_keeps_the_hints(tmp_path):
    """Version 11 adds refusals and the link of hints (Ä-34, AE-36)."""
    path = tmp_path / "version10.db"
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("DROP TABLE recall_hint")
        connection.execute("DROP TABLE measure_refusal")
        connection.execute(VERSION10_HINTS)
        connection.execute(
            "INSERT INTO recall_hint (id, patient_id, rule_id, kind, status,"
            " due_on, reason, created_at) VALUES (7, 1, 2, 'overdue',"
            " 'open', '2003-04-12', 'Kein Check-up dokumentiert',"
            " '2026-12-01 08:00:00.000000')"
        )
    connection.close()
    database = Database(path)
    database.create_schema()
    database.upgrade_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(recall_hint)")
    }
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    stored = connection.execute(
        "SELECT id, status, refusal_id FROM recall_hint"
    ).fetchall()
    connection.close()
    assert "refusal_id" in columns
    assert "measure_refusal" in tables
    assert stored == [(7, "open", None)]
    assert {"uq_recall_hint_open", "ix_recall_hint_status_kind"} <= indexes(
        path
    )


def test_update_adds_the_switch_of_the_shortcuts(tmp_path):
    """Version 12 keeps the shortcuts of existing accounts on (Ä-05)."""
    path = tmp_path / "version11.db"
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    with connection:
        connection.execute(
            "ALTER TABLE user_account DROP COLUMN shortcuts_enabled"
        )
        connection.execute(
            "INSERT INTO user_account (username, title, first_name,"
            " last_name, display_name, role, active, password_hash,"
            " must_change_password, is_test_account, failed_attempts,"
            " locked_until, created_at, version) VALUES ('sabine.keller',"
            " 'Dr.', 'Sabine', 'Keller', 'Dr. Sabine Keller', 'doctor', 1,"
            " ?, 0, 1, 0, NULL, '2026-12-01 08:00:00.000000', 3)",
            (shared_hash(PASSWORD),),
        )
    connection.close()
    database = Database(path)
    database.create_schema()
    database.upgrade_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    stored = connection.execute(
        "SELECT username, shortcuts_enabled, version FROM user_account"
    ).fetchall()
    connection.close()
    assert stored == [("sabine.keller", 1, 3)]


def test_update_adds_the_risk_factors(tmp_path):
    """Version 13 adds the table of the risk factors (US-24, AE-39)."""
    path = tmp_path / "version12.db"
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("DROP TABLE risk_factor")
        connection.execute(
            "INSERT INTO system_info (id, schema_version, first_start_at,"
            " last_start_at, start_count) VALUES (1, 12,"
            " '2026-12-01 08:00:00.000000', '2026-12-01 08:00:00.000000', 3)"
        )
    connection.close()
    database = Database(path)
    database.create_schema()
    database.upgrade_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    version = connection.execute(
        "SELECT schema_version FROM system_info"
    ).fetchone()[0]
    connection.close()
    assert "risk_factor" in tables
    assert version == SCHEMA_VERSION


def test_update_adds_the_family_history(tmp_path):
    """Version 14 adds the table of the family history (US-25, AE-40)."""
    path = tmp_path / "version13.db"
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("DROP TABLE family_history_entry")
        connection.execute(
            "INSERT INTO system_info (id, schema_version, first_start_at,"
            " last_start_at, start_count) VALUES (1, 13,"
            " '2026-12-01 08:00:00.000000', '2026-12-01 08:00:00.000000', 3)"
        )
    connection.close()
    database = Database(path)
    database.create_schema()
    database.upgrade_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    indexes = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        )
    }
    version = connection.execute(
        "SELECT schema_version FROM system_info"
    ).fetchone()[0]
    connection.close()
    assert "family_history_entry" in tables
    assert "ix_family_history_entry_patient_id" in indexes
    assert version == SCHEMA_VERSION == 14
