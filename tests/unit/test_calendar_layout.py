"""Tests of the calendar table and the conflict timeline (AE-27)."""

from datetime import date, datetime, time

from praxisrecall.domain.appointments import (
    AppointmentKind,
    AppointmentStatus,
    AppointmentTime,
    TimeSlot,
)
from praxisrecall.services.calendar_service import (
    AppointmentConflictError,
    AppointmentView,
    CalendarColumn,
    CalendarView,
)
from praxisrecall.web.calendar_layout import (
    DEFAULT_HOURS,
    build_grid,
    build_timeline,
    hour_range,
)

DAY = date(2026, 12, 2)
MORNING = (TimeSlot(time(8), time(10)),)


def at(hour: int, minute: int = 0) -> datetime:
    """Return a point in time on 2 December 2026."""
    return datetime.combine(DAY, time(hour, minute))


def appointment(start, minutes, status=AppointmentStatus.PLANNED, key=1):
    """Return a view of an appointment of Anna Berger."""
    return AppointmentView(
        id=key,
        patient_id=1,
        patient_name="Berger, Anna",
        patient_last_name="Berger",
        birth_date=date(1968, 4, 12),
        doctor_id=7,
        doctor_name="Dr. Sabine Keller",
        start=start,
        minutes=minutes,
        kind=AppointmentKind.FOLLOW_UP,
        status=status,
        version=1,
    )


def view(appointments, now=None, slots=MORNING):
    """Return a day view with one column."""
    column = CalendarColumn(
        DAY, 7, "Dr. Sabine Keller", list(slots), appointments
    )
    return CalendarView(
        mode="tag",
        day=DAY,
        first_day=DAY,
        last_day=DAY,
        doctor_id=7,
        columns=[column],
        now=now or datetime(2026, 12, 1, 9, 0),
        without_office_hours=[],
    )


def cells(grid):
    """Return kind, first row and span of all cells in order."""
    return [
        (cell.kind, index, cell.rows)
        for index, row in enumerate(grid.rows)
        for cell in row.cells
    ]


def test_compact_name_with_initial():
    """Narrow calendar columns show "Nachname, V." (Ä-36)."""
    assert appointment(at(8), 20).compact_name == "Berger, A."


def test_rows_of_five_minutes_and_appointments_spanning_rows():
    """An appointment spans one row per five minutes (AE-27)."""
    grid = build_grid(view([appointment(at(8, 30), 20)]))
    assert len(grid.rows) == 24
    assert grid.rows[0].hour == "08:00"
    assert grid.rows[12].hour == "09:00"
    assert cells(grid) == [
        ("free", 0, 6),
        ("appointment", 6, 4),
        ("free", 10, 2),
        ("free", 12, 6),
        ("free", 18, 6),
    ]


def test_cancelled_appointments_are_listed_below_the_table():
    """Cancelled appointments free their period (US-12 AK 7)."""
    cancelled = appointment(at(8, 30), 20, AppointmentStatus.CANCELLED)
    grid = build_grid(view([cancelled]))
    assert ("appointment", 6, 4) not in cells(grid)
    assert grid.aside == [[cancelled]]


def test_time_in_the_past_and_outside_office_hours():
    """Past office hours cannot be booked; closed time is marked."""
    grid = build_grid(
        view([], now=at(8, 50), slots=[TimeSlot(time(8), time(9))])
    )
    assert cells(grid)[:2] == [("past", 0, 11), ("free", 11, 1)]
    grid = build_grid(view([], slots=[TimeSlot(time(8, 30), time(9, 30))]))
    assert cells(grid)[0] == ("closed", 0, 6)


def labels(grid):
    """Return the texts shown in cells without appointments."""
    return [
        cell.label for row in grid.rows for cell in row.cells if cell.label
    ]


def test_breaks_differ_from_time_without_office_hours():
    """A gap between two windows is a break with its own text (D07)."""
    slots = [TimeSlot(time(8), time(9)), TimeSlot(time(10), time(11))]
    grid = build_grid(view([], slots=slots))
    assert cells(grid) == [
        ("free", 0, 6),
        ("free", 6, 6),
        ("break", 12, 12),
        ("free", 24, 6),
        ("free", 30, 6),
    ]
    assert labels(grid) == ["Pause"]
    closed = build_grid(view([], slots=[]))
    assert {kind for kind, _, _ in cells(closed)} == {"closed"}
    assert labels(closed) == ["Keine Sprechzeit"]
    short = build_grid(view([], slots=[TimeSlot(time(8, 10), time(9))]))
    assert cells(short)[0] == ("closed", 0, 2)
    assert labels(short) == []


def test_hours_follow_office_hours_and_appointments():
    """The table covers office hours and all appointments."""
    assert hour_range(view([]).columns) == (8, 10)
    late = appointment(at(18, 30), 30)
    assert hour_range(view([late]).columns) == (8, 19)
    assert hour_range([]) == DEFAULT_HOURS


def test_timeline_shows_busy_requested_and_suggested_periods():
    """The conflict timeline shows collision and suggestion (D08)."""
    busy = appointment(at(9), 20)
    conflict = AppointmentConflictError(
        "Überschneidung",
        AppointmentTime(at(9, 10), 15),
        at(9, 20),
        [TimeSlot(time(8), time(12))],
        [busy],
    )
    timeline = build_timeline(conflict)
    assert [label for label, _ in timeline.ticks] == [
        "08:00",
        "08:30",
        "09:00",
        "09:30",
    ]
    titles = [title for title, _ in timeline.rows]
    assert titles == ["Belegt", "Gewünscht", "Vorschlag"]
    busy_row = [(s.kind, s.span) for s in timeline.rows[0][1]]
    assert busy_row == [("empty", 12), ("busy", 4), ("empty", 8)]
    requested = [(s.kind, s.span) for s in timeline.rows[1][1]]
    assert requested == [("empty", 14), ("requested", 3), ("empty", 7)]
    suggestion = [(s.kind, s.span) for s in timeline.rows[2][1]]
    assert suggestion == [("empty", 16), ("suggestion", 3), ("empty", 5)]
