"""
Technical prototype for concurrent database access (AP 2.3, R04).

The tests use two prototype tables outside the application schema. They
show why PraxisRecall takes over the transaction control (AE-04) and
that writing units of work and version counters prevent double
bookings and lost updates (GR-08, GR-18, NFA-16). In phase 3 the same
scenarios are tested with the real appointment service.
"""

import sqlite3
import threading
import time

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from praxisrecall.domain.errors import ConcurrentModificationError
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.versioning import VersionedMixin, ensure_version

DOCTOR = "Dr. Keller"
#: Pause between check and insert that widens the window for a race.
RACE_PAUSE_SECONDS = 0.3


class PrototypeBase(DeclarativeBase):
    """Declarative base of the prototype tables."""


class Booking(PrototypeBase):
    """
    Simplified appointment of one doctor (prototype only).

    attributes:
    - id: primary key
    - doctor: name of the doctor
    - starts_at: start in minutes after midnight
    - ends_at: end in minutes after midnight
    """

    __tablename__ = "prototype_booking"

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor: Mapped[str]
    starts_at: Mapped[int]
    ends_at: Mapped[int]


class Note(VersionedMixin, PrototypeBase):
    """
    Versioned text entry (prototype only).

    attributes:
    - id: primary key
    - text: content of the entry
    """

    __tablename__ = "prototype_note"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]


@pytest.fixture
def prototype_db(database):
    """Provide a database that contains the prototype tables."""
    database.create_schema(PrototypeBase.metadata)
    return database


def count_overlaps(session: Session, start: int, end: int) -> int:
    """
    Count bookings of the doctor that overlap the given period.

    Two periods overlap if each begins before the other ends (GR-16).

    input arguments:
    - session: session of the running unit of work
    - start, end: period in minutes after midnight
    dependencies:
    - none
    output arguments:
    Number of overlapping bookings (int)
    """
    query = select(func.count()).where(
        Booking.doctor == DOCTOR,
        Booking.starts_at < end,
        Booking.ends_at > start,
    )
    return session.scalar(query)


def count_bookings(database: Database) -> int:
    """
    Count all bookings of the prototype table.

    input arguments:
    - database: database with the prototype tables
    dependencies:
    - none
    output arguments:
    Number of bookings (int)
    """
    with database.unit_of_work() as uow:
        return uow.session.scalar(select(func.count(Booking.id)))


def book(database: Database, start: int, end: int, pause=0.0) -> bool:
    """
    Book a period if it is free, with check and insert in one unit.

    input arguments:
    - database: database with the prototype tables
    - start, end: period in minutes after midnight
    - pause: seconds to wait between check and insert
    dependencies:
    - count_overlaps
    output arguments:
    True if the booking was saved, False on a conflict
    """
    with database.unit_of_work(write=True) as uow:
        if count_overlaps(uow.session, start, end):
            return False
        time.sleep(pause)
        uow.session.add(Booking(doctor=DOCTOR, starts_at=start, ends_at=end))
        return True


def book_naively(path, start: int, end: int, barrier) -> bool:
    """
    Book a period with the default transaction handling of sqlite3.

    The barrier lets both workstations finish their check before one
    of them inserts.

    input arguments:
    - path: path of the database file
    - start, end: period in minutes after midnight
    - barrier: threading.Barrier shared by the workstations
    dependencies:
    - none
    output arguments:
    True if the booking was saved, False on a conflict
    """
    connection = sqlite3.connect(path, timeout=10)
    try:
        overlaps = connection.execute(
            "SELECT COUNT(*) FROM prototype_booking "
            "WHERE doctor = ? AND starts_at < ? AND ends_at > ?",
            (DOCTOR, end, start),
        ).fetchone()[0]
        barrier.wait(timeout=10)
        if overlaps:
            return False
        connection.execute(
            "INSERT INTO prototype_booking (doctor, starts_at, ends_at) "
            "VALUES (?, ?, ?)",
            (DOCTOR, start, end),
        )
        connection.commit()
        return True
    finally:
        connection.close()


def run_parallel(*calls):
    """
    Run functions in parallel threads, like several workstations.

    input arguments:
    - calls: functions without arguments
    dependencies:
    - none
    output arguments:
    List of the return values in the order of the calls
    """
    results = [None] * len(calls)
    errors = []

    def run(index, call):
        """Run one call and keep its result or its exception."""
        try:
            results[index] = call()
        except Exception as error:
            errors.append(error)

    threads = [
        threading.Thread(target=run, args=(index, call))
        for index, call in enumerate(calls)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    if errors:
        raise errors[0]
    return results


def create_note(database: Database, text: str) -> int:
    """
    Save a new versioned note.

    input arguments:
    - database: database with the prototype tables
    - text: content of the note
    dependencies:
    - none
    output arguments:
    Primary key of the new note (int)
    """
    with database.unit_of_work(write=True) as uow:
        note = Note(text=text)
        uow.session.add(note)
        uow.session.flush()
        return note.id


def update_note(database: Database, note_id: int, version: int, text: str):
    """
    Change a note that was opened in the given version (GR-08).

    input arguments:
    - database: database with the prototype tables
    - note_id: primary key of the note
    - version: version the form was opened with
    - text: new content
    dependencies:
    - ensure_version
    output arguments:
    none; raises ConcurrentModificationError for an outdated version
    """
    with database.unit_of_work(write=True) as uow:
        note = uow.session.get(Note, note_id)
        ensure_version(note, version)
        note.text = text


def test_naive_driver_transactions_allow_double_booking(prototype_db):
    """Default sqlite3 handling lets two workstations book one slot."""
    barrier = threading.Barrier(2)
    path = prototype_db.path
    results = run_parallel(
        lambda: book_naively(path, 480, 500, barrier),
        lambda: book_naively(path, 480, 500, barrier),
    )
    assert results == [True, True]
    assert count_bookings(prototype_db) == 2


def test_writing_units_of_work_prevent_double_booking(prototype_db):
    """Only one of two simultaneous bookings is saved (GR-18, NFA-16)."""
    barrier = threading.Barrier(2)

    def attempt():
        """Book the same slot after both workstations are ready."""
        barrier.wait(timeout=10)
        return book(prototype_db, 480, 500, pause=RACE_PAUSE_SECONDS)

    results = run_parallel(attempt, attempt)
    assert sorted(results) == [False, True]
    assert count_bookings(prototype_db) == 1


def test_adjacent_appointments_do_not_overlap(prototype_db):
    """An appointment may begin exactly when another one ends."""
    assert book(prototype_db, 480, 500) is True
    assert book(prototype_db, 500, 520) is True
    assert book(prototype_db, 490, 510) is False


def test_transaction_starts_before_first_read(prototype_db):
    """The first query of a unit of work is part of its transaction."""
    with prototype_db.unit_of_work() as uow:
        driver_connection = uow.session.connection().connection
        assert driver_connection.dbapi_connection.in_transaction


def test_reading_does_not_block_writing(prototype_db):
    """A reading workstation does not block a saving one (AE-03)."""
    with prototype_db.unit_of_work() as uow:
        count_overlaps(uow.session, 0, 1440)
        results = run_parallel(lambda: book(prototype_db, 480, 500))
    assert results == [True]


def test_reading_unit_of_work_never_saves(prototype_db):
    """Changes in a reading unit of work are discarded."""
    with prototype_db.unit_of_work() as uow:
        uow.session.add(Booking(doctor=DOCTOR, starts_at=0, ends_at=10))
        uow.session.flush()
    assert count_bookings(prototype_db) == 0


def test_loaded_data_stay_readable_after_reading(prototype_db):
    """Objects of a reading unit of work stay readable afterwards."""
    note_id = create_note(prototype_db, "Erstfassung")
    with prototype_db.unit_of_work() as uow:
        note = uow.session.get(Note, note_id)
    assert (note.text, note.version) == ("Erstfassung", 1)


def test_outdated_form_version_is_rejected(prototype_db):
    """Saving an outdated version is rejected, nothing is lost (GR-08)."""
    note_id = create_note(prototype_db, "Erstfassung")
    with prototype_db.unit_of_work() as uow:
        opened_version = uow.session.get(Note, note_id).version
    update_note(prototype_db, note_id, opened_version, "Arbeitsplatz B")
    with pytest.raises(ConcurrentModificationError):
        update_note(prototype_db, note_id, opened_version, "Arbeitsplatz A")
    with prototype_db.unit_of_work() as uow:
        note = uow.session.get(Note, note_id)
    assert (note.text, note.version) == ("Arbeitsplatz B", 2)


def test_version_column_catches_lost_update_without_check(prototype_db):
    """The version check of the UPDATE statement is a safety net."""
    note_id = create_note(prototype_db, "Erstfassung")
    with prototype_db.unit_of_work() as uow:
        outdated_note = uow.session.get(Note, note_id)
    update_note(prototype_db, note_id, 1, "Arbeitsplatz B")
    with pytest.raises(ConcurrentModificationError):
        with prototype_db.unit_of_work(write=True) as uow:
            uow.session.add(outdated_note)
            outdated_note.text = "Arbeitsplatz A"
