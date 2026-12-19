"""
Simplified example of the layers of PraxisRecall.

An appointment is booked through the four layers web, services, domain
and persistence. The example omits SQLAlchemy, version counters, access
protocol, permissions and recall hints and uses the module sqlite3
directly. Identifiers and comments are English; texts shown to users are
German.
"""

import os
import sqlite3
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta


# ----------------------------------------------------------- domain layer
@dataclass(frozen=True)
class AppointmentTime:
    """
    Requested period of an appointment.

    attributes:
    - start: local beginning of the appointment
    - minutes: duration in minutes
    """

    start: datetime
    minutes: int

    @property
    def end(self) -> datetime:
        """
        Return the local end of the appointment.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        End of the appointment (datetime)
        """
        return self.start + timedelta(minutes=self.minutes)


class ConflictError(Exception):
    """The requested period overlaps another appointment (GR-16)."""


def overlaps(first: AppointmentTime, second: AppointmentTime) -> bool:
    """
    Check whether two appointments overlap (GR-16).

    input arguments:
    - first, second: appointments to compare
    dependencies:
    - none
    output arguments:
    True if each begins before the other ends, otherwise False
    """
    return first.start < second.end and second.start < first.end


# ------------------------------------------------------ persistence layer
class UnitOfWork:
    """
    Transaction of one business operation (AE-04).

    attributes:
    - connection: open connection while the unit of work runs
    """

    def __init__(self, path: str, write: bool) -> None:
        """
        Prepare a reading or writing unit of work.

        input arguments:
        - path: file of the database
        - write: True for a writing unit of work
        dependencies:
        - none
        output arguments:
        none
        """
        self._path, self._write = path, write
        self.connection = None

    def __enter__(self) -> "UnitOfWork":
        """
        Open the connection and begin the transaction.

        input arguments:
        - none
        dependencies:
        - sqlite3.connect
        output arguments:
        The unit of work itself
        """
        # No implicit transactions: the example sends BEGIN itself.
        self.connection = sqlite3.connect(
            self._path, timeout=10, isolation_level=None
        )
        begin = "BEGIN IMMEDIATE" if self._write else "BEGIN DEFERRED"
        self.connection.execute(begin)
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        """
        Commit without error, otherwise roll back; close the connection.

        input arguments:
        - exc_type, exc_value, traceback: exception of the block, if any
        dependencies:
        - none
        output arguments:
        none
        """
        self.connection.execute("COMMIT" if exc_type is None else "ROLLBACK")
        self.connection.close()


class Database:
    """
    SQLite database of the example.

    attributes:
    - path: file of the database
    """

    def __init__(self, path: str) -> None:
        """
        Create the table of the appointments.

        input arguments:
        - path: file of the database
        dependencies:
        - UnitOfWork
        output arguments:
        none
        """
        self.path = path
        with self.unit_of_work(write=True) as uow:
            uow.connection.execute(
                "CREATE TABLE IF NOT EXISTS appointment "
                "(start TEXT NOT NULL, minutes INTEGER NOT NULL)"
            )

    def unit_of_work(self, write: bool) -> UnitOfWork:
        """
        Return a new unit of work for one operation.

        input arguments:
        - write: True for a writing unit of work
        dependencies:
        - UnitOfWork
        output arguments:
        The unit of work (UnitOfWork)
        """
        return UnitOfWork(self.path, write)


# --------------------------------------------------------- service layer
class CalendarService:
    """Operations of the calendar (simplified)."""

    def __init__(self, database: Database) -> None:
        """
        Keep the database of the service.

        input arguments:
        - database: database of the example
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database

    def book(self, timing: AppointmentTime) -> None:
        """
        Check for conflicts and store the appointment in one transaction.

        input arguments:
        - timing: requested period
        dependencies:
        - Database.unit_of_work, overlaps
        output arguments:
        none; raises ConflictError if the period is taken (GR-18)
        """
        with self._database.unit_of_work(write=True) as uow:
            rows = uow.connection.execute(
                "SELECT start, minutes FROM appointment"
            ).fetchall()
            for start, minutes in rows:
                other = AppointmentTime(datetime.fromisoformat(start), minutes)
                if overlaps(timing, other):
                    raise ConflictError("Der Zeitraum ist bereits belegt.")
            uow.connection.execute(
                "INSERT INTO appointment VALUES (?, ?)",
                (timing.start.isoformat(), timing.minutes),
            )


# ------------------------------------------------------------- web layer
def new_appointment(service: CalendarService, form: dict) -> str:
    """
    Handle the form of dialog D08 (strongly simplified view).

    input arguments:
    - service: calendar service of the application
    - form: submitted values start (ISO format) and minutes
    dependencies:
    - CalendarService.book
    output arguments:
    German message for the user (str)
    """
    timing = AppointmentTime(
        datetime.fromisoformat(form["start"]), int(form["minutes"])
    )
    try:
        service.book(timing)
    except ConflictError as error:
        return f"Nicht gespeichert: {error}"
    return "Der Termin wurde gespeichert."


if __name__ == "__main__":
    calendar = CalendarService(
        Database(os.path.join(tempfile.mkdtemp(), "beispiel.db"))
    )
    request = {"start": "2027-01-11T09:00", "minutes": "20"}
    messages = []

    def workstation() -> None:
        """Book the same period as the other workstation."""
        messages.append(new_appointment(calendar, request))

    # Two workstations book the same period at the same time.
    threads = [threading.Thread(target=workstation) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for message in sorted(messages):
        print(message)
