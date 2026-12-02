"""
Layout of the calendar and of the conflict timeline (D07, D08, AE-27).

The content security policy allows no inline styles. Appointments
therefore get their size from table cells: in the calendar one row
stands for five minutes and an appointment spans as many rows as it
lasts; in the timeline of a conflict one column stands for five minutes.
"""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from praxisrecall.domain.appointments import (
    AppointmentStatus,
    TimeSlot,
    time_label,
)

#: Minutes per row of the calendar and per column of the timeline.
STEP = 5
#: Hours shown when no office hours and appointments exist.
DEFAULT_HOURS = (8, 18)
#: Free time is split into links at full and half hours.
FREE_SPLIT = 30
#: Texts at the beginning of times that cannot be booked.
LABELS = {"break": "Pause", "closed": "Keine Sprechzeit"}
#: Rows a cell needs at least to show its text.
LABEL_ROWS = 3


@dataclass(frozen=True)
class Cell:
    """
    Cell of the calendar table.

    attributes:
    - kind: "appointment", "free" (bookable), "past" (office hours in
      the past), "break" (between two windows of office hours on the
      same day) or "closed" (no office hours)
    - rows: number of five-minute rows the cell spans
    - appointment: appointment shown in the cell, or None
    - start, end: local period of the cell
    - doctor_id: doctor of the column the cell belongs to
    - label: text shown at the beginning of a break or of time without
      office hours, otherwise None
    """

    kind: str
    rows: int
    start: datetime
    end: datetime
    appointment: object | None = None
    doctor_id: int = 0
    label: str | None = None


@dataclass(frozen=True)
class Row:
    """
    Row of the calendar table, five minutes long.

    attributes:
    - start: local time of day the row begins
    - hour: label of the hour on its first row, otherwise None
    - hour_rows: rows the label spans
    - cells: cells beginning in this row, in column order
    """

    start: time
    hour: str | None
    hour_rows: int
    cells: list[Cell]

    @property
    def full_hour(self) -> bool:
        """Return True for the first row of an hour."""
        return self.start.minute == 0

    @property
    def half_hour(self) -> bool:
        """Return True for the row at half past the hour."""
        return self.start.minute == FREE_SPLIT


@dataclass(frozen=True)
class Grid:
    """
    Calendar as a table (D07).

    attributes:
    - rows: rows of five minutes
    - aside: per column the cancelled appointments and appointments
      that do not fit into the table, listed below it
    """

    rows: list[Row]
    aside: list[list] = field(default_factory=list)


def _minutes(moment: time) -> int:
    """
    Convert a time of day into minutes after midnight.

    input arguments:
    - moment: time of day
    dependencies:
    - none
    output arguments:
    Minutes after midnight (int)
    """
    return moment.hour * 60 + moment.minute


def hour_range(columns) -> tuple[int, int]:
    """
    Determine the hours a calendar has to show.

    input arguments:
    - columns: columns of the calendar view
    dependencies:
    - _minutes
    output arguments:
    First and last full hour (tuple), the default without content
    """
    starts, ends = [], []
    for column in columns:
        for slot in column.office_hours:
            starts.append(_minutes(slot.start))
            ends.append(_minutes(slot.end))
        for entry in column.appointments:
            if entry.status is not AppointmentStatus.CANCELLED:
                starts.append(_minutes(entry.start.time()))
                ends.append(
                    min(24 * 60, _minutes(entry.start.time()) + entry.minutes)
                )
    if not starts:
        return DEFAULT_HOURS
    first = min(starts) // 60
    return first, max(-(-max(ends) // 60), first + 1)


def _office(slots: list[TimeSlot], start: datetime) -> bool:
    """
    Check whether five minutes from a point lie within office hours.

    input arguments:
    - slots: office hours of the day
    - start: local beginning of the five minutes
    dependencies:
    - none
    output arguments:
    True if one window contains the five minutes
    """
    end = start + timedelta(minutes=STEP)
    for slot in slots:
        slot_start, slot_end = slot.on(start.date())
        if slot_start <= start and end <= slot_end:
            return True
    return False


def _between(slots: list[TimeSlot], start: datetime) -> bool:
    """
    Check whether five minutes lie between two windows of office hours.

    input arguments:
    - slots: office hours of the day
    - start: local beginning of five minutes outside office hours
    dependencies:
    - none
    output arguments:
    True if one window ends before and another begins after them
    """
    windows = [slot.on(start.date()) for slot in slots]
    end = start + timedelta(minutes=STEP)
    return any(window_end <= start for _, window_end in windows) and any(
        end <= window_start for window_start, _ in windows
    )


def _column_cells(column, base: datetime, rows: int, now: datetime):
    """
    Divide one column of the calendar into cells.

    input arguments:
    - column: column of the calendar view
    - base: local beginning of the first row on the day of the column
    - rows: number of rows
    - now: current local point in time
    dependencies:
    - _office, _between
    output arguments:
    Cells by first row (dict) and appointments shown below the table
    """

    def at(index: int) -> datetime:
        return base + timedelta(minutes=STEP * index)

    occupied = [False] * rows
    cells: dict[int, Cell] = {}
    aside = [
        entry
        for entry in column.appointments
        if entry.status is AppointmentStatus.CANCELLED
    ]
    for entry in column.appointments:
        if entry.status is AppointmentStatus.CANCELLED:
            continue
        index = int((entry.start - base).total_seconds() // (STEP * 60))
        span = min(max(1, -(-entry.minutes // STEP)), rows - index)
        if index < 0 or span < 1 or any(occupied[index : index + span]):
            aside.append(entry)
            continue
        occupied[index : index + span] = [True] * span
        cells[index] = Cell(
            "appointment",
            span,
            entry.start,
            entry.end,
            appointment=entry,
            doctor_id=column.doctor_id,
        )

    def state(index: int) -> str:
        if _office(column.office_hours, at(index)):
            return "free" if at(index) > now else "past"
        return (
            "break" if _between(column.office_hours, at(index)) else "closed"
        )

    index = 0
    while index < rows:
        if occupied[index]:
            index += 1
            continue
        kind = state(index)
        begins = index == 0 or occupied[index - 1] or state(index - 1) != kind
        split = FREE_SPLIT if kind == "free" else 60
        end = index + 1
        while (
            end < rows
            and not occupied[end]
            and state(end) == kind
            and (STEP * end + _minutes(base.time())) % split
        ):
            end += 1
        shown = begins and end - index >= LABEL_ROWS
        cells[index] = Cell(
            kind,
            end - index,
            at(index),
            at(end),
            doctor_id=column.doctor_id,
            label=LABELS.get(kind) if shown else None,
        )
        index = end
    return cells, sorted(aside, key=lambda entry: entry.start)


def build_grid(view) -> Grid:
    """
    Arrange a calendar view as a table of five-minute rows (D07).

    input arguments:
    - view: day or week view (CalendarView)
    dependencies:
    - hour_range, _column_cells
    output arguments:
    Table with rows and the appointments listed below it (Grid)
    """
    first, last = hour_range(view.columns)
    rows = (last - first) * 60 // STEP
    per_column, aside = [], []
    for column in view.columns:
        base = datetime.combine(column.day, time(first))
        cells, listed = _column_cells(column, base, rows, view.now)
        per_column.append(cells)
        aside.append(listed)
    table = []
    for index in range(rows):
        minutes = first * 60 + STEP * index
        start = time(minutes // 60, minutes % 60)
        table.append(
            Row(
                start=start,
                hour=time_label(start) if start.minute == 0 else None,
                hour_rows=min(60 // STEP, rows - index),
                cells=[cells[index] for cells in per_column if index in cells],
            )
        )
    return Grid(rows=table, aside=aside)


@dataclass(frozen=True)
class Segment:
    """
    Part of a row of the conflict timeline.

    attributes:
    - kind: "empty", "closed", "busy", "requested" or "suggestion"
    - span: number of five-minute columns
    - label: text inside the segment
    """

    kind: str
    span: int
    label: str = ""


@dataclass(frozen=True)
class Timeline:
    """
    Timeline of the day around a conflict (D08, figure 6).

    attributes:
    - ticks: labels of half hours with their span in columns
    - rows: pairs of row title and segments
    """

    ticks: list[tuple[str, int]]
    rows: list[tuple[str, list[Segment]]]


def _segments(window_start, columns, periods, background):
    """
    Divide a row of the timeline into segments.

    input arguments:
    - window_start: local beginning of the timeline
    - columns: number of five-minute columns
    - periods: triples of beginning, end and (kind, label)
    - background: function returning the kind of an empty column
    dependencies:
    - none
    output arguments:
    Segments in time order (list)
    """
    marks: list[tuple[str, str] | None] = [None] * columns
    for start, end, mark in periods:
        first = int((start - window_start).total_seconds() // (STEP * 60))
        last = -(-int((end - window_start).total_seconds()) // (STEP * 60))
        for index in range(max(first, 0), min(last, columns)):
            marks[index] = mark
    segments: list[Segment] = []
    index = 0
    while index < columns:
        mark = marks[index] or (background(index), "")
        end = index + 1
        while end < columns and (marks[end] or (background(end), "")) == mark:
            end += 1
        segments.append(Segment(mark[0], end - index, mark[1]))
        index = end
    return segments


def build_timeline(conflict) -> Timeline:
    """
    Arrange the day around a conflict as a timeline (D08).

    The timeline shows an hour before the requested appointment until
    half an hour after it or after the suggestion.

    input arguments:
    - conflict: AppointmentConflictError of the booking
    dependencies:
    - _segments, _office
    output arguments:
    Timeline with rows for busy, requested and suggested periods
    """
    requested = conflict.requested
    latest = max(requested.end, conflict.suggestion_end or requested.end)
    day_start = datetime.combine(requested.start.date(), time.min)
    start = max(day_start, requested.start - timedelta(hours=1))
    start = start.replace(minute=start.minute - start.minute % FREE_SPLIT)
    end = latest + timedelta(minutes=FREE_SPLIT)
    end = end.replace(minute=end.minute - end.minute % FREE_SPLIT)
    if end <= latest:
        end += timedelta(minutes=FREE_SPLIT)
    columns = int((end - start).total_seconds() // (STEP * 60))

    def office(index: int) -> str:
        moment = start + timedelta(minutes=STEP * index)
        return "empty" if _office(conflict.office_hours, moment) else "closed"

    ticks = []
    for index in range(0, columns, FREE_SPLIT // STEP):
        moment = start + timedelta(minutes=STEP * index)
        ticks.append(
            (time_label(moment), min(FREE_SPLIT // STEP, columns - index))
        )
    busy = [
        (entry.start, entry.end, ("busy", entry.short_label))
        for entry in conflict.busy
    ]
    rows = [
        ("Belegt", _segments(start, columns, busy, office)),
        (
            "Gewünscht",
            _segments(
                start,
                columns,
                [(requested.start, requested.end, ("requested", "neu"))],
                lambda index: "empty",
            ),
        ),
    ]
    if conflict.suggestion is not None:
        rows.append(
            (
                "Vorschlag",
                _segments(
                    start,
                    columns,
                    [
                        (
                            conflict.suggestion,
                            conflict.suggestion_end,
                            ("suggestion", "frei"),
                        )
                    ],
                    lambda index: "empty",
                ),
            )
        )
    return Timeline(ticks=ticks, rows=rows)
