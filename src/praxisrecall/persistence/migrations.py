"""
Updates of databases created by earlier versions (NFA-24, AE-31).

Creating the schema adds missing tables, but no missing columns of an
existing table. Every step of this module checks the structure of the
database first and changes it only if needed, so all steps run on every
start: a new database needs none of them, a database of an earlier
version gets exactly the missing ones. The data stay in place (NFA-24).
"""

from sqlalchemy import Connection, text

from praxisrecall.domain.accounts import (
    split_display_name,
    unique_username,
    username_for,
)
from praxisrecall.persistence.models import SCHEMA_VERSION, Base


def _columns(connection: Connection, table: str) -> set[str]:
    """
    Read the column names of a table.

    input arguments:
    - connection: open connection inside a transaction
    - table: name of the table (fixed in this module)
    dependencies:
    - none
    output arguments:
    Column names; empty if the table does not exist yet
    """
    rows = connection.exec_driver_sql(f"PRAGMA table_info({table})")
    return {row[1] for row in rows}


def split_account_names(connection: Connection) -> list[tuple[str, str]]:
    """
    Split the names of accounts (schema version 9, Ä-28).

    The former name field is split into title, first and last name, and
    every account gets the user name vorname.nachname. The new names are
    set in two passes, so that a name that another account gives up in
    the same update never collides with the unique index.

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - split_display_name, username_for, unique_username
    output arguments:
    Pairs of former and new user name of all accounts (list)
    """
    columns = _columns(connection, "user_account")
    if not columns or "first_name" in columns:
        return []
    for statement in (
        "ALTER TABLE user_account ADD COLUMN title VARCHAR(10)",
        "ALTER TABLE user_account ADD COLUMN first_name VARCHAR(60) "
        "NOT NULL DEFAULT ''",
        "ALTER TABLE user_account ADD COLUMN last_name VARCHAR(60) "
        "NOT NULL DEFAULT ''",
    ):
        connection.exec_driver_sql(statement)
    accounts = connection.execute(
        text("SELECT id, username, display_name FROM user_account ORDER BY id")
    ).all()
    taken: set[str] = set()
    changes = []
    for account in accounts:
        title, first_name, last_name = split_display_name(account.display_name)
        username = unique_username(username_for(first_name, last_name), taken)
        taken.add(username)
        changes.append((account, title, first_name, last_name, username))
    for account, *_ in changes:
        connection.execute(
            text("UPDATE user_account SET username = :name WHERE id = :id"),
            {"name": f"#update-{account.id}", "id": account.id},
        )
    for account, title, first_name, last_name, username in changes:
        connection.execute(
            text(
                "UPDATE user_account SET username = :username, "
                "title = :title, first_name = :first, last_name = :last "
                "WHERE id = :id"
            ),
            {
                "username": username,
                "title": title,
                "first": first_name,
                "last": last_name,
                "id": account.id,
            },
        )
    return [(account.username, username) for account, *_, username in changes]


def record_schema_version(connection: Connection) -> None:
    """
    Record the current schema version in the system information.

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - SCHEMA_VERSION
    output arguments:
    none; a new database without system information stays unchanged
    """
    connection.execute(
        text(
            "UPDATE system_info SET schema_version = :version "
            "WHERE schema_version < :version"
        ),
        {"version": SCHEMA_VERSION},
    )


def link_hints_to_refusals(connection: Connection) -> None:
    """
    Add the link of a hint to its refusal (schema version 11, Ä-34).

    The table of refusals itself is new and is created with the other
    missing tables before the update runs.

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - _columns
    output arguments:
    none
    """
    columns = _columns(connection, "recall_hint")
    if columns and "refusal_id" not in columns:
        connection.exec_driver_sql(
            "ALTER TABLE recall_hint ADD COLUMN refusal_id INTEGER "
            "REFERENCES measure_refusal (id)"
        )


def add_shortcut_setting(connection: Connection) -> None:
    """
    Add the switch of the keyboard shortcuts (schema version 12, Ä-05).

    Existing accounts keep the shortcuts switched on, as new ones do.

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - _columns
    output arguments:
    none
    """
    columns = _columns(connection, "user_account")
    if columns and "shortcuts_enabled" not in columns:
        connection.exec_driver_sql(
            "ALTER TABLE user_account ADD COLUMN shortcuts_enabled BOOLEAN "
            "NOT NULL DEFAULT 1"
        )


def create_missing_indexes(connection: Connection) -> None:
    """
    Create the indexes of the models that an existing database lacks.

    Creating the tables adds their indexes only to new databases; this
    step adds those introduced later, e.g. with version 10 (AE-35).

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - Base.metadata
    output arguments:
    none
    """
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(connection, checkfirst=True)


def upgrade(connection: Connection) -> list[tuple[str, str]]:
    """
    Bring a database of an earlier version to the current schema.

    Runs on every start and after every restore of a backup (NFA-17).

    input arguments:
    - connection: open connection inside a writing transaction
    dependencies:
    - split_account_names, link_hints_to_refusals,
      add_shortcut_setting, create_missing_indexes,
      record_schema_version
    output arguments:
    Pairs of former and new user names changed by the update (list)
    """
    renamed = split_account_names(connection)
    link_hints_to_refusals(connection)
    add_shortcut_setting(connection)
    create_missing_indexes(connection)
    record_schema_version(connection)
    return renamed
