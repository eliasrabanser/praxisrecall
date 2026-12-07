"""
Consistent copies of the database file (NFA-17, AE-33).

The online backup API of SQLite copies a database page by page while
other connections keep working; in WAL mode the copy shows the state of
one point in time. Copies are switched to the rollback journal, so that
a backup is one self-contained file without -wal and -shm files.
Restoring uses the same API in the opposite direction: SQLite writes
all pages in one transaction, so the database either holds the whole
backup or stays as it was.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from praxisrecall.domain.backups import (
    MSG_DAMAGED_BACKUP,
    MSG_NEWER_BACKUP,
    MSG_NO_ADMINISTRATION,
    BackupContents,
    InvalidBackupError,
    RestoreFailedError,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import SCHEMA_VERSION

#: Maximum time a copy waits for a lock of the database.
LOCK_TIMEOUT_SECONDS = 10
_HEADER_SIZE = 100
_MAGIC = b"SQLite format 3\x00"
#: Bytes 18 and 19 of the header are 1 in rollback mode and 2 in WAL
#: mode; a copy in WAL mode may lack changes kept in its -wal file.
_ROLLBACK_MODE = b"\x01\x01"
_REQUIRED_TABLES = frozenset(
    {"system_info", "user_account", "access_log", "patient", "change_record"}
)


def copy_database(source: Path, target: Path) -> None:
    """
    Copy a database consistently into a new, self-contained file.

    input arguments:
    - source: path of the database to copy, e.g. the practice database
    - target: path of the copy; an existing file is overwritten
    dependencies:
    - sqlite3 online backup API
    output arguments:
    none; raises sqlite3.Error or OSError if the copy fails
    """
    with (
        closing(
            sqlite3.connect(source, timeout=LOCK_TIMEOUT_SECONDS)
        ) as origin,
        closing(sqlite3.connect(target)) as copy,
    ):
        origin.backup(copy)
        copy.execute("PRAGMA journal_mode = DELETE")


def restore_database(source: Path, target: Path) -> None:
    """
    Replace the content of a database with that of a backup.

    The target keeps its journal mode. No other connection may use the
    target meanwhile (Database.exclusive).

    input arguments:
    - source: path of the checked backup
    - target: path of the database to replace
    dependencies:
    - sqlite3 online backup API
    output arguments:
    none; raises RestoreFailedError if SQLite cannot copy the backup,
    the target is unchanged then
    """
    try:
        with (
            closing(sqlite3.connect(source)) as backup,
            closing(
                sqlite3.connect(target, timeout=LOCK_TIMEOUT_SECONDS)
            ) as database,
        ):
            backup.backup(database)
    except sqlite3.Error as error:
        raise RestoreFailedError() from error


def _check_header(path: Path) -> None:
    """
    Check that a file is an SQLite database in rollback mode.

    input arguments:
    - path: path of the file
    dependencies:
    - none
    output arguments:
    none; raises InvalidBackupError
    """
    try:
        with path.open("rb") as file:
            header = file.read(_HEADER_SIZE)
    except OSError as error:
        raise InvalidBackupError() from error
    if (
        len(header) < _HEADER_SIZE
        or not header.startswith(_MAGIC)
        or header[18:20] != _ROLLBACK_MODE
    ):
        raise InvalidBackupError()


def _count(connection: sqlite3.Connection, query: str, *values) -> int:
    """
    Run a counting query.

    input arguments:
    - connection: open connection to a backup
    - query: SELECT statement with one numeric result (fixed text)
    - values: values of the placeholders
    dependencies:
    - none
    output arguments:
    The result of the query (int)
    """
    return int(connection.execute(query, values).fetchone()[0])


def inspect_backup(path: Path) -> BackupContents:
    """
    Check that a file can be restored and read its key figures.

    The file must be a complete, undamaged PraxisRecall database whose
    schema this version can read and that contains an active account
    of the administration. The file is opened read only.

    input arguments:
    - path: path of a local copy of the backup
    dependencies:
    - _check_header, _count, SCHEMA_VERSION
    output arguments:
    Key figures of the backup (BackupContents); raises
    InvalidBackupError with the reason
    """
    _check_header(path)
    try:
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("PRAGMA query_only = ON")
            result = connection.execute("PRAGMA integrity_check").fetchone()
            if result is None or result[0] != "ok":
                raise InvalidBackupError(MSG_DAMAGED_BACKUP)
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if not _REQUIRED_TABLES <= tables:
                raise InvalidBackupError()
            row = connection.execute(
                "SELECT schema_version FROM system_info WHERE id = 1"
            ).fetchone()
            if row is None:
                raise InvalidBackupError()
            version = int(row[0])
            if version > SCHEMA_VERSION:
                raise InvalidBackupError(
                    MSG_NEWER_BACKUP.format(
                        found=version, current=SCHEMA_VERSION
                    )
                )
            administrators = _count(
                connection,
                "SELECT count(*) FROM user_account "
                "WHERE role = ? AND active = 1",
                Role.ADMINISTRATION.value,
            )
            if not administrators:
                raise InvalidBackupError(MSG_NO_ADMINISTRATION)
            return BackupContents(
                schema_version=version,
                patients=_count(connection, "SELECT count(*) FROM patient"),
                accounts=_count(
                    connection, "SELECT count(*) FROM user_account"
                ),
            )
    except sqlite3.Error as error:
        raise InvalidBackupError() from error
