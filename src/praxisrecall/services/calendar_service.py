"""
Office hours, appointments and calendar (US-12, US-13, D07, D08).

Booking checks the office hours (GR-15) and existing appointments
(GR-16) and stores the appointment in the same writing unit of work.
SQLite serializes writing transactions (BEGIN IMMEDIATE), so two
workstations booking the same period are checked one after the other
and exactly one booking is stored (GR-18, NFA-16).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select

from praxisrecall.domain.appointments import (
    MSG_DOCTOR,
    MSG_PATIENT,
    WEEKDAY_NAMES,
    AppointmentKind,
    AppointmentStatus,
    AppointmentTime,
    TimeSlot,
    can_complete,
    check_appointment_time,
    check_office_hour,
    fits_office_hours,
    next_free_start,
    overlaps,
    time_label,
    week_start,
)
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import local_day_start, local_to_utc, to_local
from praxisrecall.domain.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.patients import MSG_REQUIRED
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    Appointment,
    OfficeHour,
    Patient,
    UserAccount,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.history_service import record_change
from praxisrecall.services.recall_check import link_hint, run_check
from praxisrecall.services.record_base import (
    RecordServiceBase,
    Register,
    snapshot,
)

#: Kinds of entries in the change history.
ENTITY_APPOINTMENT = "appointment"
ENTITY_OFFICE_HOUR = "office_hour"
_MSG_NOT_PLANNED = "Der Termin ist bereits abgesagt oder abgeschlossen."
_MSG_TOO_EARLY = "Ein Termin lässt sich erst ab seinem Tag abschließen."


@dataclass(frozen=True)
class OfficeHourView:
    """
    Window of office hours as shown in the calendar (D07).

    attributes:
    - id: primary key
    - weekday: 0 for Monday to 6 for Sunday
    - slot: local beginning and end
    """

    id: int
    weekday: int
    slot: TimeSlot

    @property
    def weekday_name(self) -> str:
        """Return the German name of the weekday."""
        return WEEKDAY_NAMES[self.weekday]


@dataclass(frozen=True)
class AppointmentView:
    """
    Appointment as shown in calendar, record and start page.

    attributes:
    - id: primary key
    - patient_id: patient of the appointment
    - patient_name: "Nachname, Vorname"
    - patient_last_name: last name for short labels
    - birth_date: date of birth of the patient
    - doctor_id: treating doctor
    - doctor_name: name of the treating doctor
    - start: local beginning
    - minutes: duration in minutes
    - kind: kind of appointment
    - status: planned, completed or cancelled
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    patient_id: int
    patient_name: str
    patient_last_name: str
    birth_date: date
    doctor_id: int
    doctor_name: str
    start: datetime
    minutes: int
    kind: AppointmentKind
    status: AppointmentStatus
    version: int

    @property
    def end(self) -> datetime:
        """Return the local end of the appointment."""
        return self.start + timedelta(minutes=self.minutes)

    @property
    def period(self) -> str:
        """Return the period as text, e.g. "09:00–09:20"."""
        return f"{time_label(self.start)}–{time_label(self.end)}"

    @property
    def planned(self) -> bool:
        """Return True while the appointment is planned."""
        return self.status is AppointmentStatus.PLANNED

    @property
    def compact_name(self) -> str:
        """Return the last name with the initial, e.g. "Berger, A." (Ä-36)."""
        first_name = self.patient_name.removeprefix(
            f"{self.patient_last_name}, "
        )
        return f"{self.patient_last_name}, {first_name[:1]}."

    @property
    def short_label(self) -> str:
        """Return a short description, e.g. "Kontrolle · Hoffmann"."""
        return f"{self.kind.label} · {self.patient_last_name}"


@dataclass(frozen=True)
class CalendarColumn:
    """
    One column of the calendar: one doctor on one day (D07).

    attributes:
    - day: calendar day
    - doctor_id: doctor of the column
    - doctor_name: name of the doctor
    - office_hours: windows of the office hours on that weekday
    - appointments: appointments on that day, cancelled ones included
    """

    day: date
    doctor_id: int
    doctor_name: str
    office_hours: list[TimeSlot]
    appointments: list[AppointmentView]


@dataclass(frozen=True)
class CalendarView:
    """
    Day or week of the calendar (D07, US-13).

    attributes:
    - mode: "tag" for the day view or "woche" for the week view
    - day: day the view was opened for
    - first_day, last_day: first and last day of the view
    - doctor_id: filtered doctor, or None for all doctors (day view)
    - columns: columns in display order
    - now: current local point in time
    - without_office_hours: names of shown doctors without office hours
    """

    mode: str
    day: date
    first_day: date
    last_day: date
    doctor_id: int | None
    columns: list[CalendarColumn]
    now: datetime
    without_office_hours: list[str]


class AppointmentConflictError(DomainError):
    """
    A booking overlaps another appointment or leaves the office hours.

    attributes:
    - message: German description naming the existing appointment
    - requested: requested beginning and duration
    - suggestion: local beginning of the next free window, or None
    - office_hours: windows of the office hours on that day
    - busy: appointments of the doctor on that day that are not cancelled
    """

    def __init__(
        self,
        message: str,
        requested: AppointmentTime,
        suggestion: datetime | None,
        office_hours: list[TimeSlot],
        busy: list[AppointmentView],
    ) -> None:
        """
        Create the conflict with everything the dialog D08 shows.

        input arguments:
        - message: German description of the conflict
        - requested: requested beginning and duration
        - suggestion: next free beginning, or None
        - office_hours: windows of the office hours on that day
        - busy: appointments of the doctor on that day
        dependencies:
        - none
        output arguments:
        none
        """
        super().__init__(message)
        self.requested = requested
        self.suggestion = suggestion
        self.office_hours = office_hours
        self.busy = busy

    @property
    def suggestion_end(self) -> datetime | None:
        """Return the end of the suggested window, or None."""
        if self.suggestion is None:
            return None
        return self.suggestion + timedelta(minutes=self.requested.minutes)


def _local(timestamp: datetime) -> datetime:
    """
    Convert a stored UTC point in time into local time without zone.

    input arguments:
    - timestamp: point in time in UTC without time zone
    dependencies:
    - to_local
    output arguments:
    Local point in time without time zone (datetime)
    """
    return to_local(timestamp).replace(tzinfo=None)


def appointment_view(entry: Appointment) -> AppointmentView:
    """
    Convert a stored appointment into its view.

    input arguments:
    - entry: stored appointment with patient and doctor
    dependencies:
    - _local
    output arguments:
    View of the appointment (AppointmentView)
    """
    patient = entry.patient
    return AppointmentView(
        id=entry.id,
        patient_id=patient.id,
        patient_name=f"{patient.last_name}, {patient.first_name}",
        patient_last_name=patient.last_name,
        birth_date=patient.birth_date,
        doctor_id=entry.doctor_id,
        doctor_name=entry.doctor.display_name,
        start=_local(entry.starts_at),
        minutes=entry.duration_minutes,
        kind=entry.kind,
        status=entry.status,
        version=entry.version,
    )


def _number(value: str | None) -> int | None:
    """
    Read a primary key from a form or address.

    input arguments:
    - value: submitted text, or None
    dependencies:
    - none
    output arguments:
    The number, or None if the text is no number
    """
    return int(value) if value and value.isdigit() else None


class CalendarService(RecordServiceBase):
    """Use cases of office hours, appointments and calendar."""

    # ----- doctors and office hours -----------------------------------

    def doctors(self) -> list[tuple[int, str]]:
        """
        List the active doctors who can have appointments (US-12).

        input arguments:
        - none
        dependencies:
        - _active_doctors
        output arguments:
        Pairs of primary key and name, ordered by name (list)
        """
        with self._database.unit_of_work() as uow:
            return [
                (doctor.id, doctor.display_name)
                for doctor in self._active_doctors(uow.session)
            ]

    @staticmethod
    def _active_doctors(session) -> list[UserAccount]:
        """
        Query the active doctors ordered by name.

        input arguments:
        - session: session of the running unit of work
        dependencies:
        - none
        output arguments:
        Active doctor accounts (list)
        """
        return list(
            session.scalars(
                select(UserAccount)
                .where(
                    UserAccount.role == Role.DOCTOR,
                    UserAccount.active.is_(True),
                )
                .order_by(UserAccount.display_name)
            )
        )

    @staticmethod
    def _doctor(session, doctor_id: int | None) -> UserAccount | None:
        """
        Load an active doctor.

        input arguments:
        - session: session of the running unit of work
        - doctor_id: primary key, or None
        dependencies:
        - none
        output arguments:
        The doctor, or None if there is no such active doctor
        """
        if doctor_id is None:
            return None
        account = session.get(UserAccount, doctor_id)
        if account is None or not account.active:
            return None
        return account if account.role is Role.DOCTOR else None

    @staticmethod
    def _slots(session, doctor_ids: list[int]) -> dict:
        """
        Load the office hours of doctors per weekday.

        input arguments:
        - session: session of the running unit of work
        - doctor_ids: primary keys of the doctors
        dependencies:
        - none
        output arguments:
        Windows per (doctor, weekday), ordered by time (dict)
        """
        slots: dict[tuple[int, int], list[TimeSlot]] = {}
        rows = session.scalars(
            select(OfficeHour)
            .where(OfficeHour.doctor_id.in_(doctor_ids))
            .order_by(OfficeHour.starts)
        )
        for row in rows:
            key = (row.doctor_id, row.weekday)
            slots.setdefault(key, []).append(TimeSlot(row.starts, row.ends))
        return slots

    def office_hours(self, doctor_id: int) -> list[OfficeHourView]:
        """
        List the office hours of a doctor (D07).

        input arguments:
        - doctor_id: primary key of an active doctor
        dependencies:
        - _doctor
        output arguments:
        Windows ordered by weekday and time (list); raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            if self._doctor(uow.session, doctor_id) is None:
                raise NotFoundError()
            rows = uow.session.scalars(
                select(OfficeHour)
                .where(OfficeHour.doctor_id == doctor_id)
                .order_by(OfficeHour.weekday, OfficeHour.starts)
            )
            return [
                OfficeHourView(
                    row.id, row.weekday, TimeSlot(row.starts, row.ends)
                )
                for row in rows
            ]

    @staticmethod
    def office_hour_content(row: OfficeHour) -> dict:
        """
        Describe a window of office hours for the change history.

        input arguments:
        - row: stored window
        dependencies:
        - time_label
        output arguments:
        Content of the window (dict)
        """
        return {
            "doctor_id": row.doctor_id,
            "weekday": row.weekday,
            "starts": time_label(row.starts),
            "ends": time_label(row.ends),
        }

    def add_office_hour(
        self, user_id: int, doctor_id: int, entered: dict[str, str]
    ) -> None:
        """
        Add a window to the office hours of a doctor (US-12 AK 5).

        Existing appointments stay as they are (GR-30).

        input arguments:
        - user_id: person changing the office hours
        - doctor_id: primary key of an active doctor
        - entered: form values weekday, start and end
        dependencies:
        - check_office_hour, record_change
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            if self._doctor(uow.session, doctor_id) is None:
                raise NotFoundError()
            weekday = _number(entered.get("weekday"))
            existing = self._slots(uow.session, [doctor_id]).get(
                (doctor_id, weekday), []
            )
            data, errors = check_office_hour(entered, existing)
            if errors:
                raise ValidationError(errors)
            row = OfficeHour(
                doctor_id=doctor_id,
                weekday=data.weekday,
                starts=data.slot.start,
                ends=data.slot.end,
            )
            uow.session.add(row)
            uow.session.flush()
            record_change(
                uow.session,
                user_id,
                ENTITY_OFFICE_HOUR,
                row.id,
                None,
                self.office_hour_content(row),
                self._clock(),
            )

    def remove_office_hour(
        self, user_id: int, doctor_id: int, office_hour_id: int
    ) -> None:
        """
        Remove a window from the office hours (US-12 AK 5, GR-30).

        input arguments:
        - user_id: person changing the office hours
        - doctor_id: doctor the window belongs to
        - office_hour_id: primary key of the window
        dependencies:
        - record_change
        output arguments:
        none; raises NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            row = uow.session.get(OfficeHour, office_hour_id)
            if row is None or row.doctor_id != doctor_id:
                raise NotFoundError()
            record_change(
                uow.session,
                user_id,
                ENTITY_OFFICE_HOUR,
                row.id,
                self.office_hour_content(row),
                {},
                self._clock(),
            )
            uow.session.delete(row)

    # ----- calendar views ---------------------------------------------

    @staticmethod
    def _appointments(session, doctor_ids, first_day, last_day, cancelled):
        """
        Load the appointments of doctors on local days.

        input arguments:
        - session: session of the running unit of work
        - doctor_ids: primary keys of the doctors
        - first_day, last_day: first and last local day
        - cancelled: True to include cancelled appointments
        dependencies:
        - local_day_start, appointment_view
        output arguments:
        Views ordered by beginning (list)
        """
        query = (
            select(Appointment)
            .where(
                Appointment.doctor_id.in_(doctor_ids),
                Appointment.starts_at >= local_day_start(first_day),
                Appointment.starts_at
                < local_day_start(last_day + timedelta(days=1)),
            )
            .order_by(Appointment.starts_at, Appointment.id)
        )
        if not cancelled:
            query = query.where(
                Appointment.status != AppointmentStatus.CANCELLED
            )
        return [appointment_view(entry) for entry in session.scalars(query)]

    def week(self, doctor_id: int, day: date) -> CalendarView:
        """
        Open the week view of one doctor (D07, US-13).

        Saturday and Sunday appear only if the doctor has office hours
        or appointments on them.

        input arguments:
        - doctor_id: primary key of an active doctor
        - day: any day of the week
        dependencies:
        - _slots, _appointments
        output arguments:
        Week view (CalendarView); raises NotFoundError
        """
        monday = week_start(day)
        sunday = monday + timedelta(days=6)
        with self._database.unit_of_work() as uow:
            doctor = self._doctor(uow.session, doctor_id)
            if doctor is None:
                raise NotFoundError()
            slots = self._slots(uow.session, [doctor.id])
            appointments = self._appointments(
                uow.session, [doctor.id], monday, sunday, True
            )
            name = doctor.display_name
        days = [monday + timedelta(days=offset) for offset in range(7)]
        busy_days = {entry.start.date() for entry in appointments}
        shown = [
            current
            for current in days
            if current.weekday() < 5
            or slots.get((doctor_id, current.weekday()))
            or current in busy_days
        ]
        columns = [
            CalendarColumn(
                day=current,
                doctor_id=doctor_id,
                doctor_name=name,
                office_hours=slots.get((doctor_id, current.weekday()), []),
                appointments=[
                    entry
                    for entry in appointments
                    if entry.start.date() == current
                ],
            )
            for current in shown
        ]
        return CalendarView(
            mode="woche",
            day=day,
            first_day=monday,
            last_day=sunday,
            doctor_id=doctor_id,
            columns=columns,
            now=self.now_local(),
            without_office_hours=[] if slots else [name],
        )

    def day(self, day: date, doctor_id: int | None = None) -> CalendarView:
        """
        Open the day view, one column per doctor (D07, US-13).

        input arguments:
        - day: calendar day
        - doctor_id: filtered doctor, or None for all active doctors
        dependencies:
        - _active_doctors, _slots, _appointments
        output arguments:
        Day view (CalendarView); raises NotFoundError for an unknown
        doctor
        """
        with self._database.unit_of_work() as uow:
            if doctor_id is None:
                doctors = self._active_doctors(uow.session)
            else:
                doctor = self._doctor(uow.session, doctor_id)
                if doctor is None:
                    raise NotFoundError()
                doctors = [doctor]
            ids = [doctor.id for doctor in doctors]
            names = {doctor.id: doctor.display_name for doctor in doctors}
            slots = self._slots(uow.session, ids)
            appointments = self._appointments(uow.session, ids, day, day, True)
        columns = [
            CalendarColumn(
                day=day,
                doctor_id=key,
                doctor_name=names[key],
                office_hours=slots.get((key, day.weekday()), []),
                appointments=[
                    entry for entry in appointments if entry.doctor_id == key
                ],
            )
            for key in ids
        ]
        with_hours = {key for key, _ in slots}
        return CalendarView(
            mode="tag",
            day=day,
            first_day=day,
            last_day=day,
            doctor_id=doctor_id,
            columns=columns,
            now=self.now_local(),
            without_office_hours=[
                names[key] for key in ids if key not in with_hours
            ],
        )

    def day_list(self, day: date, doctor_id: int | None) -> list:
        """
        List the appointments of a day that are not cancelled (D02).

        input arguments:
        - day: calendar day
        - doctor_id: one doctor, or None for all active doctors
        dependencies:
        - _active_doctors, _appointments
        output arguments:
        Views ordered by beginning (list)
        """
        with self._database.unit_of_work() as uow:
            if doctor_id is None:
                ids = [d.id for d in self._active_doctors(uow.session)]
            else:
                ids = [doctor_id]
            return self._appointments(uow.session, ids, day, day, False)

    # ----- appointments -----------------------------------------------

    def appointment(self, appointment_id: int) -> AppointmentView:
        """
        Load one appointment for the detail panel of the calendar.

        input arguments:
        - appointment_id: primary key of the appointment
        dependencies:
        - appointment_view
        output arguments:
        View of the appointment; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            entry = uow.session.get(Appointment, appointment_id)
            if entry is None:
                raise NotFoundError()
            return appointment_view(entry)

    def patient_label(self, patient_id: int | None) -> tuple | None:
        """
        Name a patient for the booking dialog without opening the record.

        input arguments:
        - patient_id: primary key, or None
        dependencies:
        - none
        output arguments:
        Pair of primary key and "Nachname, Vorname (geb. TT.MM.JJJJ)",
        or None if there is no such patient
        """
        if patient_id is None:
            return None
        with self._database.unit_of_work() as uow:
            patient = uow.session.get(Patient, patient_id)
            if patient is None:
                return None
            born = patient.birth_date.strftime("%d.%m.%Y")
            return (
                patient.id,
                f"{patient.last_name}, {patient.first_name} (geb. {born})",
            )

    def book(self, user_id: int, entered: dict[str, str]) -> AppointmentView:
        """
        Book an appointment after the conflict check (US-12, GR-14 to GR-18).

        Booked from a recall hint, the appointment is linked with the
        hint, which is planned from then on (US-15 AK 2, GR-23).

        input arguments:
        - user_id: person booking the appointment
        - entered: form values patient_id, doctor_id, appointment_date,
          start_time, minutes and kind; hint_id if booked from a hint
        dependencies:
        - check_appointment_time, fits_office_hours, overlaps,
          next_free_start, record_change, add_access_entry, link_hint
        output arguments:
        View of the new appointment; raises ValidationError or
        AppointmentConflictError
        """
        timing, errors = check_appointment_time(entered, self.now_local())
        try:
            kind = AppointmentKind(entered.get("kind", ""))
        except ValueError:
            kind = None
            errors["kind"] = MSG_REQUIRED
        with self._database.unit_of_work(write=True) as uow:
            session = uow.session
            patient_id = _number(entered.get("patient_id"))
            if patient_id is None or session.get(Patient, patient_id) is None:
                errors["patient_id"] = MSG_PATIENT
            doctor = self._doctor(session, _number(entered.get("doctor_id")))
            slots = {}
            if doctor is None:
                errors["doctor_id"] = MSG_DOCTOR
            else:
                slots = self._slots(session, [doctor.id])
                if not slots:
                    errors["doctor_id"] = (
                        f"Für {doctor.display_name} sind keine Sprechzeiten "
                        "hinterlegt. Bitte zuerst im Kalender Sprechzeiten "
                        "eintragen."
                    )
            if errors:
                raise ValidationError(errors)
            day = timing.start.date()
            day_slots = slots.get((doctor.id, day.weekday()), [])
            busy = self._appointments(session, [doctor.id], day, day, False)
            problem = self._problem(timing, day_slots, busy, doctor)
            if problem:
                raise AppointmentConflictError(
                    problem,
                    timing,
                    next_free_start(
                        day,
                        timing.minutes,
                        day_slots,
                        [(entry.start, entry.end) for entry in busy],
                        timing.start,
                    ),
                    day_slots,
                    busy,
                )
            now = self._clock()
            entry = Appointment(
                patient_id=patient_id,
                doctor_id=doctor.id,
                starts_at=local_to_utc(timing.start),
                duration_minutes=timing.minutes,
                kind=kind,
                status=AppointmentStatus.PLANNED,
                created_at=now,
            )
            session.add(entry)
            session.flush()
            self._log(session, user_id, entry, None, now)
            hint_id = _number(entered.get("hint_id"))
            if hint_id is not None:
                link_hint(session, hint_id, entry)
            return appointment_view(entry)

    @staticmethod
    def _problem(timing, day_slots, busy, doctor) -> str | None:
        """
        Describe why a requested appointment cannot be booked.

        input arguments:
        - timing: requested beginning and duration
        - day_slots: office hours of the doctor on that weekday
        - busy: appointments of the doctor on that day, not cancelled
        - doctor: treating doctor
        dependencies:
        - fits_office_hours, overlaps
        output arguments:
        German message, or None if the appointment is possible
        """
        if not fits_office_hours(timing.start, timing.end, day_slots):
            weekday = WEEKDAY_NAMES[timing.start.weekday()]
            hours = ", ".join(slot.label for slot in day_slots)
            known = (
                f" ({hours} Uhr)"
                if hours
                else " (an diesem Tag keine Sprechzeit)"
            )
            return (
                f"Der Termin liegt außerhalb der Sprechzeiten von "
                f"{doctor.display_name} am {weekday}{known}."
            )
        for entry in busy:
            if overlaps(timing.start, timing.end, entry.start, entry.end):
                return (
                    f"Überschneidung mit „{entry.short_label}“, "
                    f"{entry.period} Uhr."
                )
        return None

    def _log(self, session, user_id, entry, before, now) -> None:
        """
        Write change history and access protocol of an appointment.

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person acting
        - entry: created or changed appointment (already flushed)
        - before: content before the change, or None at booking
        - now: point in time (UTC)
        dependencies:
        - record_change, add_access_entry
        output arguments:
        none
        """
        record_change(
            session,
            user_id,
            ENTITY_APPOINTMENT,
            entry.id,
            before,
            snapshot(entry),
            now,
        )
        action = {
            AppointmentStatus.PLANNED: AccessAction.APPOINTMENT_CREATED,
            AppointmentStatus.CANCELLED: AccessAction.APPOINTMENT_CANCELLED,
            AppointmentStatus.COMPLETED: AccessAction.APPOINTMENT_COMPLETED,
        }[entry.status]
        add_access_entry(
            session, user_id, action, now, patient_id=entry.patient_id
        )

    def _change_status(self, user_id, appointment_id, expected, status):
        """
        Cancel or complete a planned appointment (US-12 AK 7, GR-17).

        A recall hint planned with the appointment is open again after
        the recall check that follows (GR-23).

        input arguments:
        - user_id: person acting
        - appointment_id: primary key of the appointment
        - expected: version the calendar was opened with (GR-08)
        - status: new status, cancelled or completed
        dependencies:
        - ensure_version, can_complete, _log, run_check
        output arguments:
        View of the changed appointment; raises NotFoundError,
        ConcurrentModificationError or ConflictError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = uow.session.get(Appointment, appointment_id)
            if entry is None:
                raise NotFoundError()
            ensure_version(entry, expected)
            if entry.status is not AppointmentStatus.PLANNED:
                raise ConflictError(_MSG_NOT_PLANNED)
            if status is AppointmentStatus.COMPLETED and not can_complete(
                _local(entry.starts_at).date(), self.today()
            ):
                raise ConflictError(_MSG_TOO_EARLY)
            before = snapshot(entry)
            entry.status = status
            uow.session.flush()
            now = self._clock()
            self._log(uow.session, user_id, entry, before, now)
            run_check(uow.session, self.today(), now, [entry.patient_id])
            return appointment_view(entry)

    def cancel(self, user_id: int, appointment_id: int, expected: int):
        """
        Cancel an appointment; its period becomes free (US-12 AK 7).

        input arguments:
        - user_id: person cancelling
        - appointment_id: primary key of the appointment
        - expected: version the calendar was opened with (GR-08)
        dependencies:
        - _change_status
        output arguments:
        View of the cancelled appointment; raises NotFoundError,
        ConcurrentModificationError or ConflictError
        """
        return self._change_status(
            user_id, appointment_id, expected, AppointmentStatus.CANCELLED
        )

    def complete(self, user_id: int, appointment_id: int, expected: int):
        """
        Mark an appointment as completed (US-12 AK 7, Ä-17).

        input arguments:
        - user_id: person completing
        - appointment_id: primary key of the appointment
        - expected: version the calendar was opened with (GR-08)
        dependencies:
        - _change_status
        output arguments:
        View of the completed appointment; raises NotFoundError,
        ConcurrentModificationError or ConflictError
        """
        return self._change_status(
            user_id, appointment_id, expected, AppointmentStatus.COMPLETED
        )

    def register(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of appointments of a record (D04).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, appointment_view
        output arguments:
        Register with planned future appointments first and all
        earlier, completed or cancelled ones afterwards; raises
        NotFoundError
        """
        now = self.now_local()
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session,
                user_id,
                patient_id,
                AccessAction.VIEWED_APPOINTMENTS,
            )
            views = [appointment_view(entry) for entry in patient.appointments]
            upcoming = [v for v in views if v.planned and v.start > now]
            return Register(
                header=self._header(patient),
                current=upcoming,
                earlier=sorted(
                    (v for v in views if v not in upcoming),
                    key=lambda view: view.start,
                    reverse=True,
                ),
            )
