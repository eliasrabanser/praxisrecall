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
cannot interleave (GR-18, NFA-16).
"""

from pathlib import Path
from typing import Any

from sqlalchemy import URL, Connection, Engine, MetaData, create_engine, event
from sqlalchemy.orm import sessionmaker

from praxisrecall.domain.patients import compare_names
from praxisrecall.persistence.migrations import upgrade
from praxisrecall.persistence.models import Base
from praxisrecall.persistence.unit_of_work import UnitOfWork

#: Maximum time a unit of work waits for the write lock.
BUSY_TIMEOUT_SECONDS = 10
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
        - UnitOfWork
        output arguments:
        A unit of work to be used in a with block (UnitOfWork)
        """
        factory = self._write_sessions if write else self._read_sessions
        return UnitOfWork(factory, write=write)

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
