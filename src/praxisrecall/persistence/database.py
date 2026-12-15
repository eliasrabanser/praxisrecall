"""
Access to the practice database (AE-03, AE-04).

PraxisRecall stores all data in one SQLite database file in the data
directory. This module creates the SQLAlchemy engine and takes over the
transaction control from Python's sqlite3 driver: by default the driver
opens a transaction only before the first data-modifying statement, so
a preceding SELECT - for example a conflict check - would run outside
of it. The engine therefore emits its own BEGIN at the start of every
transaction: BEGIN DEFERRED for reading and BEGIN IMMEDIATE for writing
units of work. A writing unit of work thus holds the write lock from
its first statement on, and checks and changes of two workstations
cannot interleave (GR-18, NFA-16). Writing units of work of the
application wait for their turn in a queue in the order of their
arrival, so that short but frequent writers cannot keep others waiting
(NFA-25, AE-41). Backups and restores copy the file with the online
backup API of SQLite (NFA-17, AE-33).
"""

from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from sqlalchemy import URL, Connection, Engine, MetaData, create_engine, event
from sqlalchemy.orm import sessionmaker

from praxisrecall.domain.patients import compare_names
from praxisrecall.persistence.backup import copy_database, restore_database
from praxisrecall.persistence.gate import MaintenanceGate
from praxisrecall.persistence.migrations import upgrade
from praxisrecall.persistence.models import Base
from praxisrecall.persistence.unit_of_work import UnitOfWork
from praxisrecall.persistence.write_queue import WriteQueue

#: Maximum time a unit of work waits for the write lock.
BUSY_TIMEOUT_SECONDS = 10
#: Maximum time a restore waits for running units of work (NFA-17).
MAINTENANCE_TIMEOUT_SECONDS = 30
BEGIN_MODE_OPTION = "praxisrecall_begin_mode"
READ_MODE = "read"
WRITE_MODE = "write"

_BEGIN_STATEMENTS = {
    READ_MODE: "BEGIN DEFERRED",
    WRITE_MODE: "BEGIN IMMEDIATE",
}
#: Collation for alphabetical lists of names (AE-22).
NAME_COLLATION = "GERMAN_NAMES"

_CONNECTION_PRAGMAS = (
    # Referential integrity is off by default in SQLite.
    "PRAGMA foreign_keys = ON",
    # Readers do not block writers and vice versa (AE-03).
    "PRAGMA journal_mode = WAL",
    # Every commit is written to disk before it is confirmed.
    "PRAGMA synchronous = FULL",
    f"PRAGMA busy_timeout = {BUSY_TIMEOUT_SECONDS * 1000}",
)


def _configure_connection(dbapi_connection: Any, _record: Any) -> None:
    """
    Prepare a new SQLite connection (event "connect").

    Switches off the implicit transaction handling of the sqlite3
    driver and sets the pragmas of the database.

    input arguments:
    - dbapi_connection: new connection of the sqlite3 driver
    - _record: connection record of the pool (unused)
    dependencies:
    - none
    output arguments:
    none
    """
    dbapi_connection.isolation_level = None
    dbapi_connection.create_collation(NAME_COLLATION, compare_names)
    cursor = dbapi_connection.cursor()
    try:
        for pragma in _CONNECTION_PRAGMAS:
            cursor.execute(pragma)
    finally:
        cursor.close()


def _begin_transaction(connection: Connection) -> None:
    """
    Start a transaction in the requested mode (event "begin").

    input arguments:
    - connection: connection on which a transaction begins
    dependencies:
    - none
    output arguments:
    none
    """
    options = connection.get_execution_options()
    mode = options.get(BEGIN_MODE_OPTION, READ_MODE)
    connection.exec_driver_sql(_BEGIN_STATEMENTS[mode])


class Database:
    """
    SQLite practice database with reading and writing units of work.

    Units of work pass a gate that a restore closes (AE-33); writing
    units of work then take their turn in a queue (AE-41).

    attributes:
    - path: path of the database file
    - engine: SQLAlchemy engine for reading transactions
    """

    def __init__(self, path: Path) -> None:
        """
        Create the engine for the database file at the given path.

        input arguments:
        - path: path of the database file; created on first access
        dependencies:
        - _configure_connection, _begin_transaction
        output arguments:
        none
        """
        self.path = path
        url = URL.create("sqlite", database=str(path))
        self.engine: Engine = create_engine(
            url, connect_args={"timeout": BUSY_TIMEOUT_SECONDS}
        )
        event.listen(self.engine, "connect", _configure_connection)
        event.listen(self.engine, "begin", _begin_transaction)
        self._write_engine = self.engine.execution_options(
            **{BEGIN_MODE_OPTION: WRITE_MODE}
        )
        self._read_sessions = sessionmaker(
            bind=self.engine, expire_on_commit=False
        )
        self._write_sessions = sessionmaker(
            bind=self._write_engine, expire_on_commit=False
        )
        self._gate = MaintenanceGate()
        self._writers = WriteQueue()

    def create_schema(self, metadata: MetaData = Base.metadata) -> None:
        """
        Create all tables of the metadata that do not exist yet.

        input arguments:
        - metadata: table definitions; by default those of PraxisRecall
        dependencies:
        - none
        output arguments:
        none
        """
        with self._write_engine.begin() as connection:
            metadata.create_all(connection)

    def upgrade_schema(self) -> list[tuple[str, str]]:
        """
        Update a database of an earlier version (NFA-24, AE-31).

        input arguments:
        - none
        dependencies:
        - migrations.upgrade
        output arguments:
        Pairs of former and new user names changed by the update (list)
        """
        with self._write_engine.begin() as connection:
            return upgrade(connection)

    def unit_of_work(self, write: bool = False) -> UnitOfWork:
        """
        Create a unit of work for one business operation.

        input arguments:
        - write: True if the operation changes data
        dependencies:
        - UnitOfWork, WriteQueue
        output arguments:
        A unit of work to be used in a with block (UnitOfWork)
        """
        factory = self._write_sessions if write else self._read_sessions
        return UnitOfWork(
            factory,
            write=write,
            gate=self._gate,
            queue=self._writers,
            wait=BUSY_TIMEOUT_SECONDS,
        )

    def exclusive(
        self, timeout: float = MAINTENANCE_TIMEOUT_SECONDS
    ) -> AbstractContextManager[None]:
        """
        Reserve the database for a maintenance task (NFA-17, AE-33).

        Inside the with block no unit of work of another thread runs;
        those that start meanwhile wait until the block has ended.

        input arguments:
        - timeout: longest wait in seconds for running units of work
        dependencies:
        - MaintenanceGate.closed
        output arguments:
        Context manager without value; raises TimeoutError
        """
        return self._gate.closed(timeout)

    def backup_to(self, target: Path) -> None:
        """
        Copy the database consistently into a new file (NFA-17).

        input arguments:
        - target: path of the copy; an existing file is overwritten
        dependencies:
        - copy_database, MaintenanceGate.passage
        output arguments:
        none; raises sqlite3.Error or OSError if the copy fails
        """
        with self._gate.passage():
            copy_database(self.path, target)

    def restore_from(self, source: Path) -> None:
        """
        Replace all data with those of a checked backup (NFA-17).

        Must run inside the with block of exclusive(). Open connections
        are closed before and after, so that every later unit of work
        reads the restored file.

        input arguments:
        - source: path of the checked local copy of a backup
        dependencies:
        - restore_database, dispose
        output arguments:
        none; raises RestoreFailedError, the data are unchanged then
        """
        if not self._gate.held():
            raise RuntimeError("A restore requires exclusive().")
        self.dispose()
        try:
            restore_database(source, self.path)
        finally:
            self.dispose()

    def dispose(self) -> None:
        """
        Close all open connections to the database file.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self.engine.dispose()
