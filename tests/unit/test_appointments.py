"""Tests of the rules for office hours and appointments (US-12)."""

from datetime import date, datetime, time

import pytest

from praxisrecall.domain.appointments import (
    MSG_DURATION,
    MSG_OFFICE_HOURS,
    MSG_PAST,
    MSG_PAST_DATE,
    MSG_RASTER,
    MSG_WEEKDAY,
    AppointmentKind,
    TimeSlot,
    can_complete,
    check_appointment_time,
    check_office_hour,
    fits_office_hours,
    is_valid_duration,
    next_free_start,
    overlaps,
    round_up,
    week_start,
)
from praxisrecall.domain.patients import MSG_DATE

NOW = datetime(2026, 12, 1, 9, 0)
WEDNESDAY = date(2026, 12, 2)
MORNING = TimeSlot(time(8), time(12))
AFTERNOON = TimeSlot(time(14), time(17))


def at(hour: int, minute: int = 0) -> datetime:
    """Return a point in time on Wednesday, 2 December 2026."""
    return datetime.combine(WEDNESDAY, time(hour, minute))


def test_touching_periods_do_not_overlap():
    """A period beginning when another ends is allowed (3.2)."""
    assert overlaps(at(9), at(9, 20), at(9, 10), at(9, 30))
    assert not overlaps(at(9), at(9, 20), at(9, 20), at(9, 40))
    assert overlaps(at(9), at(10), at(9, 15), at(9, 30))


@pytest.mark.parametrize("weekday", ["", "7", "12", "x"])
def test_office_hours_need_a_weekday(weekday):
    """Only Monday (0) to Sunday (6) are weekdays (table 6)."""
    entered = {"weekday": weekday, "start": "08:00", "end": "12:00"}
    _, errors = check_office_hour(entered, [])
    assert errors == {"weekday": MSG_WEEKDAY}


def test_office_hours_begin_before_they_end():
    """Beginning before end (table 6)."""
    data, errors = check_office_hour(
        {"weekday": "2", "start": "08:00", "end": "12:00"}, []
    )
    assert errors == {}
    assert (data.weekday, data.slot) == (2, MORNING)
    _, errors = check_office_hour(
        {"weekday": "2", "start": "12:00", "end": "08:00"}, []
    )
    assert errors["end"].startswith(MSG_OFFICE_HOURS)


def test_office_hours_of_a_weekday_do_not_overlap():
    """Windows of one weekday may touch but not overlap (table 6)."""
    entered = {"weekday": "2", "start": "11:00", "end": "13:00"}
    _, errors = check_office_hour(entered, [MORNING])
    assert "08:00–12:00" in errors["start"]
    entered = {"weekday": "2", "start": "12:00", "end": "13:00"}
    assert check_office_hour(entered, [MORNING])[1] == {}


@pytest.mark.parametrize(
    ("minutes", "valid"),
    [
        (5, True),
        (120, True),
        (45, True),
        (0, False),
        (3, False),
        (7, False),
        (125, False),
    ],
)
def test_duration_between_5_and_120_minutes_in_steps_of_5(minutes, valid):
    """Durations follow GR-14."""
    assert is_valid_duration(minutes) is valid


def test_valid_appointment_time():
    """Day, beginning and duration are read (GR-14)."""
    timing, errors = check_appointment_time(
        {
            "appointment_date": "02.12.2026",
            "start_time": "09:05",
            "minutes": "20",
        },
        NOW,
    )
    assert errors == {}
    assert (timing.start, timing.end) == (at(9, 5), at(9, 25))


@pytest.mark.parametrize(
    ("entered", "field", "message"),
    [
        (
            {
                "appointment_date": "01.12.2026",
                "start_time": "09:00",
                "minutes": "15",
            },
            "start_time",
            MSG_PAST,
        ),
        (
            {
                "appointment_date": "30.11.2026",
                "start_time": "10:25",
                "minutes": "15",
            },
            "appointment_date",
            MSG_PAST_DATE,
        ),
        (
            {
                "appointment_date": "02.12.2026",
                "start_time": "09:07",
                "minutes": "15",
            },
            "start_time",
            MSG_RASTER,
        ),
        (
            {
                "appointment_date": "31.11.2026",
                "start_time": "09:00",
                "minutes": "15",
            },
            "appointment_date",
            MSG_DATE,
        ),
        (
            {
                "appointment_date": "02.12.2026",
                "start_time": "09:00",
                "minutes": "7",
            },
            "minutes",
            MSG_DURATION,
        ),
    ],
)
def test_invalid_appointment_times(entered, field, message):
    """New appointments begin in the future on the 5-minute raster."""
    _, errors = check_appointment_time(entered, NOW)
    assert errors == {field: message}


def test_appointment_lies_within_one_window():
    """An appointment must fit completely into one window (GR-15)."""
    slots = [MORNING, TimeSlot(time(12), time(13))]
    assert fits_office_hours(at(8), at(8, 20), slots)
    assert fits_office_hours(at(11, 40), at(12), slots)
    assert not fits_office_hours(at(7, 50), at(8, 10), slots)
    assert not fits_office_hours(at(11, 50), at(12, 10), slots)


def test_next_free_window_of_the_same_duration():
    """The suggestion skips busy periods and closed time (3.2)."""
    busy = [(at(9), at(9, 20)), (at(9, 30), at(11, 55))]
    assert next_free_start(WEDNESDAY, 10, [MORNING], busy, at(9, 5)) == at(
        9, 20
    )
    assert next_free_start(WEDNESDAY, 15, [MORNING], busy, at(9, 5)) is None
    assert next_free_start(
        WEDNESDAY, 15, [MORNING, AFTERNOON], busy, at(9, 5)
    ) == at(14)
    assert next_free_start(WEDNESDAY, 15, [MORNING], [], at(7)) == at(8)


def test_round_up_to_the_raster():
    """Suggested beginnings lie on the 5-minute raster."""
    assert round_up(at(9, 1)) == at(9, 5)
    assert round_up(at(9, 5)) == at(9, 5)


def test_completion_from_the_day_of_the_appointment():
    """Appointments can be completed from their day on (Ä-17)."""
    assert not can_complete(WEDNESDAY, date(2026, 12, 1))
    assert can_complete(WEDNESDAY, WEDNESDAY)


def test_week_starts_on_monday():
    """The week view begins on Monday."""
    assert week_start(WEDNESDAY) == date(2026, 11, 30)
    assert week_start(date(2026, 11, 30)) == date(2026, 11, 30)


def test_kinds_have_german_labels_and_default_durations():
    """All kinds of table 2 with a proposed duration (AE-26)."""
    assert [kind.label for kind in AppointmentKind] == [
        "Akutsprechstunde",
        "Check-up",
        "Impfung",
        "Kontrolle",
        "Vorsorge",
    ]
    assert all(is_valid_duration(k.default_minutes) for k in AppointmentKind)


def test_brief_kind_names_for_the_calendar_grid():
    """Only the acute hours are shortened in the grid (Ä-36)."""
    assert [kind.brief_label for kind in AppointmentKind] == [
        "Akut",
        "Check-up",
        "Impfung",
        "Kontrolle",
        "Vorsorge",
    ]
