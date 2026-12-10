"""
Rules for office hours and appointments (US-12, table 6).

The rules cover GR-14 to GR-17, GR-30 and GR-31. Office hours are local
times per weekday. Inside the domain, appointment times are local
wall-clock times; the service stores them in UTC (AE-25).
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from praxisrecall.domain.patients import MSG_DATE, MSG_REQUIRED, parse_date
from praxisrecall.domain.vitals import MSG_TIME, parse_time


class AppointmentKind(StrEnum):
    """Kind of an appointment (enumeration Terminart, table 2)."""

    ACUTE = "acute"
    CHECKUP = "checkup"
    VACCINATION = "vaccination"
    FOLLOW_UP = "follow_up"
    PREVENTION = "prevention"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            AppointmentKind.ACUTE: "Akutsprechstunde",
            AppointmentKind.CHECKUP: "Check-up",
            AppointmentKind.VACCINATION: "Impfung",
            AppointmentKind.FOLLOW_UP: "Kontrolle",
            AppointmentKind.PREVENTION: "Vorsorge",
        }[self]

    @property
    def brief_label(self) -> str:
        """Return the name in the calendar grid, "Akut" for the acute hours."""
        if self is AppointmentKind.ACUTE:
            return "Akut"
        return self.label

    @property
    def default_minutes(self) -> int:
        """Return the duration proposed for a new appointment (AE-26)."""
        return {
            AppointmentKind.ACUTE: 10,
            AppointmentKind.CHECKUP: 30,
            AppointmentKind.VACCINATION: 15,
            AppointmentKind.FOLLOW_UP: 20,
            AppointmentKind.PREVENTION: 30,
        }[self]


class AppointmentStatus(StrEnum):
    """Status of an appointment (enumeration Terminstatus, table 2)."""

    PLANNED = "planned"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {
            AppointmentStatus.PLANNED: "geplant",
            AppointmentStatus.COMPLETED: "abgeschlossen",
            AppointmentStatus.CANCELLED: "abgesagt",
        }[self]


#: German names of the weekdays, Monday first (date.weekday()).
WEEKDAY_NAMES = (
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
)
_WEEKDAY_VALUES = {str(number) for number in range(7)}
#: Limits of the duration of an appointment (GR-14).
MIN_MINUTES, MAX_MINUTES, STEP_MINUTES = 5, 120, 5
#: Raster of the calendar and of proposed start times in minutes.
RASTER = timedelta(minutes=STEP_MINUTES)

MSG_OFFICE_HOURS = "Bitte die Sprechzeiten prüfen."
MSG_WEEKDAY = "Bitte einen Wochentag auswählen."
MSG_DURATION = (
    "Bitte eine Dauer von 5 bis 120 Minuten in 5-Minuten-Schritten wählen."
)
MSG_PAST = "Der Termin muss in der Zukunft beginnen."
MSG_PAST_DATE = "Das Datum darf nicht in der Vergangenheit liegen."
MSG_RASTER = "Bitte eine Uhrzeit im 5-Minuten-Raster wählen, z. B. 09:05."
MSG_PATIENT = "Bitte eine Patient:in auswählen."
MSG_DOCTOR = "Bitte eine Ärzt:in auswählen."


def time_label(moment: time | datetime) -> str:
    """
    Format a time of day as HH:MM.

    input arguments:
    - moment: time or point in time
    dependencies:
    - none
    output arguments:
    Text such as "09:05"
    """
    return moment.strftime("%H:%M")


@dataclass(frozen=True, order=True)
class TimeSlot:
    """
    Window of the office hours on one weekday (Sprechzeit).

    attributes:
    - start: local beginning of the window
    - end: local end of the window
    """

    start: time
    end: time

    @property
    def label(self) -> str:
        """Return the window as text, e.g. "08:00–12:00"."""
        return f"{time_label(self.start)}–{time_label(self.end)}"

    def on(self, day: date) -> tuple[datetime, datetime]:
        """
        Place the window on a calendar day.

        input arguments:
        - day: calendar day
        dependencies:
        - none
        output arguments:
        Local beginning and end on that day (tuple of datetime)
        """
        return datetime.combine(day, self.start), datetime.combine(
            day, self.end
        )


def overlaps(
    first_start: datetime,
    first_end: datetime,
    second_start: datetime,
    second_end: datetime,
) -> bool:
    """
    Check whether two periods overlap (GR-16, specification 3.2).

    Two periods overlap if each begins before the other ends; a period
    that begins exactly when the other ends does not overlap.

    input arguments:
    - first_start, first_end: first period
    - second_start, second_end: second period
    dependencies:
    - none
    output arguments:
    True if the periods overlap
    """
    return first_start < second_end and second_start < first_end


@dataclass(frozen=True)
class OfficeHourData:
    """
    Checked window of office hours (D07).

    attributes:
    - weekday: 0 for Monday to 6 for Sunday
    - slot: local beginning and end
    """

    weekday: int
    slot: TimeSlot


def check_office_hour(
    entered: dict[str, str], existing: list[TimeSlot]
) -> tuple[OfficeHourData | None, dict[str, str]]:
    """
    Check a new window of office hours (table 6, D07).

    input arguments:
    - entered: form values weekday ("0" to "6"), start and end (HH:MM)
    - existing: windows already stored for the same weekday
    dependencies:
    - parse_time, overlaps
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    weekday_text = entered.get("weekday", "")
    weekday = int(weekday_text) if weekday_text in _WEEKDAY_VALUES else None
    if weekday is None:
        errors["weekday"] = MSG_WEEKDAY
    start = parse_time(entered.get("start", ""))
    end = parse_time(entered.get("end", ""))
    if start is None:
        errors["start"] = MSG_TIME
    if end is None:
        errors["end"] = MSG_TIME
    if start is not None and end is not None and start >= end:
        errors["end"] = (
            f"{MSG_OFFICE_HOURS} Der Beginn muss vor dem Ende liegen."
        )
    if errors:
        return None, errors
    slot = TimeSlot(start, end)
    day = date(2026, 1, 5)  # any day; only the times are compared
    for other in existing:
        if overlaps(*slot.on(day), *other.on(day)):
            errors["start"] = (
                f"{MSG_OFFICE_HOURS} Sie überschneiden sich mit "
                f"{other.label} Uhr."
            )
            return None, errors
    return OfficeHourData(weekday, slot), {}


@dataclass(frozen=True)
class AppointmentTime:
    """
    Checked local beginning and duration of an appointment.

    attributes:
    - start: local beginning
    - minutes: duration in minutes
    """

    start: datetime
    minutes: int

    @property
    def end(self) -> datetime:
        """Return the local end of the appointment."""
        return self.start + timedelta(minutes=self.minutes)


def is_valid_duration(minutes: int) -> bool:
    """
    Check the duration of an appointment (GR-14).

    input arguments:
    - minutes: duration in minutes
    dependencies:
    - none
    output arguments:
    True for 5 to 120 minutes in steps of 5 minutes
    """
    return MIN_MINUTES <= minutes <= MAX_MINUTES and (
        minutes % STEP_MINUTES == 0
    )


def check_appointment_time(
    entered: dict[str, str], now: datetime
) -> tuple[AppointmentTime | None, dict[str, str]]:
    """
    Check day, beginning and duration of a new appointment (GR-14).

    A beginning in the past is reported at the field that causes it: a
    past day at the date, a past time of today at the beginning.

    input arguments:
    - entered: form values appointment_date (TT.MM.JJJJ), start_time
      (HH:MM) and minutes
    - now: current local point in time
    dependencies:
    - parse_date, parse_time, is_valid_duration
    output arguments:
    Checked time and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    day_text = entered.get("appointment_date", "")
    day = parse_date(day_text) if day_text.strip() else None
    if not day_text.strip():
        errors["appointment_date"] = MSG_REQUIRED
    elif day is None:
        errors["appointment_date"] = MSG_DATE
    start = parse_time(entered.get("start_time", ""))
    if start is None:
        errors["start_time"] = MSG_TIME
    elif start.minute % STEP_MINUTES:
        errors["start_time"] = MSG_RASTER
    minutes_text = entered.get("minutes", "")
    minutes = int(minutes_text) if minutes_text.isdigit() else 0
    if not is_valid_duration(minutes):
        errors["minutes"] = MSG_DURATION
    if errors:
        return None, errors
    if day < now.date():
        return None, {"appointment_date": MSG_PAST_DATE}
    beginning = datetime.combine(day, start)
    if beginning <= now:
        return None, {"start_time": MSG_PAST}
    return AppointmentTime(beginning, minutes), {}


def fits_office_hours(
    start: datetime, end: datetime, slots: list[TimeSlot]
) -> bool:
    """
    Check whether an appointment lies within one window (GR-15).

    input arguments:
    - start, end: local beginning and end of the appointment
    - slots: office hours of the doctor on the weekday of the day
    dependencies:
    - none
    output arguments:
    True if one window contains the whole appointment
    """
    for slot in slots:
        slot_start, slot_end = slot.on(start.date())
        if slot_start <= start and end <= slot_end:
            return True
    return False


def round_up(moment: datetime, step: timedelta = RASTER) -> datetime:
    """
    Round a point in time up to the next step of the raster.

    input arguments:
    - moment: local point in time
    - step: raster, five minutes by default
    dependencies:
    - none
    output arguments:
    The same point in time, or the next one on the raster
    """
    midnight = datetime.combine(moment.date(), time.min)
    steps = -(-(moment - midnight) // step)
    return midnight + steps * step


def next_free_start(
    day: date,
    minutes: int,
    slots: list[TimeSlot],
    busy: list[tuple[datetime, datetime]],
    not_before: datetime,
) -> datetime | None:
    """
    Find the next free window of a duration on a day (specification 3.2).

    input arguments:
    - day: calendar day of the requested appointment
    - minutes: duration of the requested appointment
    - slots: office hours of the doctor on that weekday
    - busy: local beginning and end of the appointments that are not
      cancelled on that day
    - not_before: earliest beginning, e.g. the requested one
    dependencies:
    - overlaps, round_up
    output arguments:
    Local beginning of the next free window, or None if the day has no
    free window of that duration after not_before
    """
    duration = timedelta(minutes=minutes)
    for slot in sorted(slots):
        slot_start, slot_end = slot.on(day)
        candidate = round_up(max(slot_start, not_before))
        while candidate + duration <= slot_end:
            clashes = [
                end
                for start, end in busy
                if overlaps(candidate, candidate + duration, start, end)
            ]
            if not clashes:
                return candidate
            candidate = round_up(max(clashes))
    return None


def can_complete(start_day: date, today: date) -> bool:
    """
    Check whether an appointment may be marked as completed (Ä-17).

    input arguments:
    - start_day: local day of the appointment
    - today: current local day
    dependencies:
    - none
    output arguments:
    True from the day of the appointment on
    """
    return start_day <= today


def week_start(day: date) -> date:
    """
    Return the Monday of the week of a day.

    input arguments:
    - day: calendar day
    dependencies:
    - none
    output arguments:
    Monday of the same week (date)
    """
    return day - timedelta(days=day.weekday())
