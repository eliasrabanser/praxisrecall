"""
Calendar (D07), booking dialog (D08) and office hours (US-12, US-13).

Doctors and medical assistants read and change calendar, appointments
and office hours; the administration has no access (table 7). The
dialogs D08 and the appointment details open as a side panel over the
calendar, as in figure 6 of the specification.
"""

from datetime import date, timedelta

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from praxisrecall.domain.appointments import (
    MAX_MINUTES,
    MIN_MINUTES,
    STEP_MINUTES,
    WEEKDAY_NAMES,
    AppointmentKind,
    can_complete,
)
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.recall import DueFilter
from praxisrecall.domain.roles import Role
from praxisrecall.services.calendar_service import AppointmentConflictError
from praxisrecall.services.recall_check import BookingHint
from praxisrecall.web.access import passive, requires
from praxisrecall.web.calendar_layout import build_grid, build_timeline
from praxisrecall.web.context import services

bp = Blueprint("calendar", __name__, url_prefix="/kalender")
register_bp = Blueprint(
    "appointments", __name__, url_prefix="/patienten/<int:patient_id>/termine"
)

#: Form fields of the booking dialog D08.
FIELDS = (
    "patient_id",
    "doctor_id",
    "appointment_date",
    "start_time",
    "minutes",
    "kind",
)
#: Number of patients offered after a search in the booking dialog.
SEARCH_HITS = 10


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


def _default_doctor(doctors: list[tuple[int, str]]) -> int | None:
    """
    Choose the doctor a calendar opens with.

    input arguments:
    - doctors: active doctors as pairs of primary key and name
    dependencies:
    - none
    output arguments:
    The logged-in doctor, otherwise the first doctor, or None
    """
    keys = [key for key, _ in doctors]
    if g.user.role is Role.DOCTOR and g.user.id in keys:
        return g.user.id
    return keys[0] if keys else None


def _state() -> dict:
    """
    Read the state of the calendar from the request (D07).

    The state consists of the view ("tag" or "woche"), the day and the
    doctor ("alle" in the day view for all doctors).

    input arguments:
    - none (parameters ansicht, datum and arzt of address or form)
    dependencies:
    - CalendarService.doctors, _default_doctor
    output arguments:
    State with the keys ansicht, datum (date), arzt (int or None) and
    doctors (dict)
    """
    values = request.values
    mode = "tag" if values.get("ansicht") == "tag" else "woche"
    try:
        day = date.fromisoformat(values.get("datum", ""))
    except ValueError:
        day = services().calendar.today()
    doctors = services().calendar.doctors()
    doctor = _number(values.get("arzt"))
    if doctor not in [key for key, _ in doctors]:
        doctor = None
    if mode == "woche" and doctor is None:
        doctor = _default_doctor(doctors)
    if mode == "tag" and values.get("arzt") is None:
        doctor = None
    return {"ansicht": mode, "datum": day, "arzt": doctor, "doctors": doctors}


def _query(state: dict, **changes) -> dict:
    """
    Turn a calendar state into address parameters.

    input arguments:
    - state: calendar state (see _state)
    - changes: parameters to replace
    dependencies:
    - none
    output arguments:
    Parameters for url_for (dict)
    """
    query = {
        "ansicht": state["ansicht"],
        "datum": state["datum"].isoformat(),
    }
    if state["arzt"] is not None:
        query["arzt"] = state["arzt"]
    query.update(changes)
    return {key: value for key, value in query.items() if value is not None}


def _calendar_view(state: dict):
    """
    Open the day or week view for a calendar state.

    input arguments:
    - state: calendar state (see _state)
    dependencies:
    - CalendarService.day, CalendarService.week
    output arguments:
    Calendar view (CalendarView), or None without active doctors
    """
    calendar = services().calendar
    if state["ansicht"] == "tag":
        return calendar.day(state["datum"], state["arzt"])
    if state["arzt"] is None:
        return None
    return calendar.week(state["arzt"], state["datum"])


def _navigation(state: dict) -> dict:
    """
    Compose the addresses for paging and switching the view.

    input arguments:
    - state: calendar state (see _state)
    dependencies:
    - _query
    output arguments:
    Addresses for previous, today, next, day and week view (dict)
    """
    step = timedelta(days=1 if state["ansicht"] == "tag" else 7)
    today = services().calendar.today().isoformat()

    def to(**changes) -> str:
        return url_for("calendar.view", **_query(state, **changes))

    doctor = state["arzt"] or _default_doctor(state["doctors"])
    return {
        "previous": to(datum=(state["datum"] - step).isoformat()),
        "today": to(datum=today),
        "next": to(datum=(state["datum"] + step).isoformat()),
        "day": url_for(
            "calendar.view",
            **_query(state, ansicht="tag", arzt=state["arzt"]),
        ),
        "week": url_for(
            "calendar.view", **_query(state, ansicht="woche", arzt=doctor)
        ),
    }


def _render(state: dict, panel: str | None = None, **context) -> str:
    """
    Render the calendar, optionally with a side panel (D07, D08).

    input arguments:
    - state: calendar state (see _state)
    - panel: template of the side panel, or None
    - context: further values for the panel
    dependencies:
    - _calendar_view, build_grid, template calendar.html
    output arguments:
    The rendered page (HTML)
    """
    view = _calendar_view(state)
    return render_template(
        "calendar.html",
        state=state,
        query=_query(state),
        view=view,
        grid=build_grid(view) if view else None,
        links=_navigation(state),
        kinds=list(AppointmentKind),
        panel=panel,
        close_url=context.pop("close_url", None)
        or url_for("calendar.view", **_query(state)),
        **context,
    )


@bp.get("")
@requires(Permission.CALENDAR_READ)
def view() -> str:
    """
    Show the day or week view of the calendar (D07, US-13).

    input arguments:
    - none (parameters ansicht, datum, arzt)
    dependencies:
    - _state, _render
    output arguments:
    The rendered calendar (HTML)
    """
    return _render(_state())


@bp.get("/raster")
@requires(Permission.CALENDAR_READ)
@passive
def grid() -> str:
    """
    Deliver the calendar table for the automatic update (US-13 AK 3, 4).

    The request does not count as activity and does not extend the
    session (NFA-05).

    input arguments:
    - none (parameters ansicht, datum, arzt)
    dependencies:
    - _state, _calendar_view, build_grid
    output arguments:
    The calendar table as HTML fragment
    """
    state = _state()
    view = _calendar_view(state)
    return render_template(
        "_calendar_grid.html",
        state=state,
        query=_query(state),
        view=view,
        grid=build_grid(view) if view else None,
    )


def _minute_options() -> list[tuple[str, str]]:
    """
    List the selectable durations (GR-14).

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Pairs of value and label, 5 to 120 minutes (list)
    """
    return [
        (str(minutes), f"{minutes} Minuten")
        for minutes in range(MIN_MINUTES, MAX_MINUTES + 1, STEP_MINUTES)
    ]


def _hint() -> BookingHint | None:
    """
    Load the recall hint an appointment is booked from (US-15).

    input arguments:
    - none (parameter hinweis of address or form)
    dependencies:
    - RecallService.booking_hint
    output arguments:
    The hint, or None without parameter or if the hint is not open
    """
    key = _number(request.values.get("hinweis"))
    return services().recall.booking_hint(key) if key is not None else None


def _origin(patient_id: int | None) -> str | None:
    """
    Return the page a booking from a hint returns to (D04 or D09).

    input arguments:
    - patient_id: person of the hint, or None
    dependencies:
    - none (parameters zurueck and filter)
    output arguments:
    Address of the overview of due measures or of the record, or None
    """
    origin = request.values.get("zurueck", "")
    if origin == "faelligkeiten":
        category = request.values.get("filter", "")
        known = {item.value for item in DueFilter}
        return url_for(
            "due.overview", filter=category if category in known else None
        )
    if origin == "akte" and patient_id is not None:
        return url_for("patients.record", patient_id=patient_id)
    return None


def _form_defaults(state: dict, hint: BookingHint | None) -> dict[str, str]:
    """
    Prefill the booking dialog from the address or a hint (D08, US-15).

    input arguments:
    - state: calendar state (see _state)
    - hint: recall hint the appointment is booked from, or None
    dependencies:
    - none
    output arguments:
    Form values (dict)
    """
    args = request.args
    kind = hint.kind.value if hint else args.get("terminart", "")
    minutes = (
        str(AppointmentKind(kind).default_minutes)
        if kind in {item.value for item in AppointmentKind}
        else "15"
    )
    doctor = state["arzt"] or _default_doctor(state["doctors"])
    day = state["datum"] if args.get("zeit") or args.get("datum") else None
    return {
        "patient_id": str(hint.patient_id)
        if hint
        else args.get("patient", ""),
        "doctor_id": str(doctor or ""),
        "appointment_date": day.strftime("%d.%m.%Y") if day else "",
        "start_time": args.get("zeit", ""),
        "minutes": minutes,
        "kind": kind,
    }


def _booking_page(state, values, fixed, hint=None, **context) -> str:
    """
    Render the booking dialog over the calendar (D08).

    After every submit the form shows entries of the person, so the
    warning before unsaved changes applies from the start. Booked from
    a recall hint, person and kind of appointment are preset and
    read-only (US-15 AK 1).

    input arguments:
    - state: calendar state (see _state)
    - values: form values
    - fixed: True if the patient is preset and read-only
    - hint: recall hint the appointment is booked from, or None
    - context: errors, conflict, timeline, search hits
    dependencies:
    - CalendarService.patient_label, _origin, _render
    output arguments:
    The rendered page (HTML)
    """
    patient = services().calendar.patient_label(_number(values["patient_id"]))
    return _render(
        state,
        "_appointment_form.html",
        values=values,
        fixed=fixed and patient is not None,
        fixed_kind=hint.kind if hint else None,
        hint=hint,
        origin=request.values.get("zurueck", ""),
        category=request.values.get("filter", ""),
        close_url=_origin(hint.patient_id if hint else None),
        patient=patient,
        doctor_options=[(str(key), name) for key, name in state["doctors"]],
        kind_options=[(kind.value, kind.label) for kind in AppointmentKind],
        kind_minutes={
            kind.value: kind.default_minutes for kind in AppointmentKind
        },
        minute_options=_minute_options(),
        errors=context.pop("errors", {}),
        unsaved=request.method == "POST",
        **context,
    )


@bp.route("/termin/neu", methods=["GET", "POST"])
@requires(Permission.CALENDAR_WRITE)
def new_appointment() -> str | Response:
    """
    Book an appointment with conflict check (D08, US-12).

    The submit buttons distinguish saving, searching a patient,
    changing the patient and taking over the suggested time.

    input arguments:
    - none (parameters of the calendar state, prefill parameters
      patient, fest, zeit, terminart, hinweis, zurueck, filter; form
      fields of FIELDS, aktion, patient_suche, vorschlag)
    dependencies:
    - CalendarService.book, PatientService.find, _hint, _origin
    output arguments:
    The dialog, or a redirect after saving: back to D09 or D04 when
    booked from a hint, otherwise to the calendar
    """
    state = _state()
    hint = _hint()
    if request.values.get("hinweis") and hint is None:
        flash(
            "Aus diesem Hinweis lässt sich kein Termin mehr anlegen; er ist "
            "bereits eingeplant oder erledigt.",
            "info",
        )
        return redirect(
            _origin(None) or url_for("calendar.view", **_query(state))
        )
    fixed = hint is not None or request.values.get("fest") == "1"
    if request.method == "GET":
        return _booking_page(state, _form_defaults(state, hint), fixed, hint)
    values = {field: request.form.get(field, "").strip() for field in FIELDS}
    if hint is not None:
        values["patient_id"] = str(hint.patient_id)
        values["kind"] = hint.kind.value
    action = request.form.get("aktion", "speichern")
    if action == "suchen":
        term = request.form.get("patient_suche", "").strip()
        hits = (
            services().patients.find(term).entries[:SEARCH_HITS]
            if term
            else []
        )
        return _booking_page(
            state, values, fixed, hint, hits=hits, term=term, searched=True
        )
    if action == "patient_aendern" and not fixed:
        values["patient_id"] = ""
        return _booking_page(state, values, fixed, hint)
    if action == "vorschlag":
        values["start_time"] = request.form.get("vorschlag", "")
        return _booking_page(state, values, fixed, hint)
    try:
        booked = services().calendar.book(
            g.user.id, dict(values, hint_id=str(hint.id) if hint else "")
        )
    except ValidationError as failure:
        return _booking_page(
            state, values, fixed, hint, errors=failure.field_errors
        )
    except AppointmentConflictError as conflict:
        return _booking_page(
            state,
            values,
            fixed,
            hint,
            errors={"start_time": conflict.message},
            conflict=conflict,
            timeline=build_timeline(conflict),
        )
    flash(
        f"Der Termin wurde gespeichert: {booked.start:%d.%m.%Y}, "
        f"{booked.period} Uhr, {booked.short_label}.",
        "info",
    )
    return redirect(
        (_origin(booked.patient_id) if hint else None)
        or url_for(
            "calendar.view",
            ansicht="woche",
            datum=booked.start.date().isoformat(),
            arzt=booked.doctor_id,
        )
    )


def _load(appointment_id: int):
    """
    Load an appointment or answer with "not found".

    input arguments:
    - appointment_id: primary key of the appointment
    dependencies:
    - CalendarService.appointment
    output arguments:
    View of the appointment; aborts with HTTP 404
    """
    try:
        return services().calendar.appointment(appointment_id)
    except NotFoundError:
        abort(404)


@bp.get("/termin/<int:appointment_id>")
@requires(Permission.CALENDAR_READ)
def appointment(appointment_id: int) -> str:
    """
    Show an appointment with its actions over the calendar (D07).

    input arguments:
    - appointment_id: primary key (parameters of the calendar state)
    dependencies:
    - _load, _render, can_complete
    output arguments:
    The calendar with the details as side panel (HTML)
    """
    entry = _load(appointment_id)
    if "datum" not in request.args:
        state = _state()
        state.update(
            datum=entry.start.date(), ansicht="woche", arzt=entry.doctor_id
        )
    else:
        state = _state()
    today = services().calendar.today()
    return _render(
        state,
        "_appointment_detail.html",
        entry=entry,
        completable=entry.planned and can_complete(entry.start.date(), today),
    )


def _change(appointment_id: int, action: str) -> Response:
    """
    Cancel or complete an appointment and return to the calendar.

    input arguments:
    - appointment_id: primary key (form fields version and calendar
      state)
    - action: "cancel" or "complete"
    dependencies:
    - CalendarService.cancel, CalendarService.complete
    output arguments:
    Redirect to the calendar
    """
    state = _state()
    version = _number(request.form.get("version"))
    calendar = services().calendar
    try:
        changed = getattr(calendar, action)(
            g.user.id, appointment_id, -1 if version is None else version
        )
    except NotFoundError:
        abort(404)
    except (ConflictError, ConcurrentModificationError) as failure:
        flash(failure.message, "error")
    else:
        verb = (
            "abgesagt"
            if action == "cancel"
            else "als abgeschlossen gekennzeichnet"
        )
        flash(
            f"Der Termin {changed.start:%d.%m.%Y}, {changed.period} Uhr, "
            f"{changed.short_label} wurde {verb}.",
            "info",
        )
    return redirect(url_for("calendar.view", **_query(state)))


@bp.post("/termin/<int:appointment_id>/absagen")
@requires(Permission.CALENDAR_WRITE)
def cancel(appointment_id: int) -> Response:
    """
    Cancel an appointment; its period becomes free (US-12 AK 7).

    input arguments:
    - appointment_id: primary key of the appointment
    dependencies:
    - _change
    output arguments:
    Redirect to the calendar
    """
    return _change(appointment_id, "cancel")


@bp.post("/termin/<int:appointment_id>/abschliessen")
@requires(Permission.CALENDAR_WRITE)
def complete(appointment_id: int) -> Response:
    """
    Mark an appointment as completed (US-12 AK 7).

    input arguments:
    - appointment_id: primary key of the appointment
    dependencies:
    - _change
    output arguments:
    Redirect to the calendar
    """
    return _change(appointment_id, "complete")


def _office_hours_page(doctor_id: int, values=None, errors=None) -> str:
    """
    Render the office hours of a doctor (D07).

    input arguments:
    - doctor_id: primary key of an active doctor
    - values: form values of a new window, or None
    - errors: German message per invalid field, or None
    dependencies:
    - CalendarService.office_hours
    output arguments:
    The rendered page (HTML)
    """
    calendar = services().calendar
    try:
        windows = calendar.office_hours(doctor_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "office_hours.html",
        doctor_id=doctor_id,
        doctors=calendar.doctors(),
        days=[
            (index, name, [w for w in windows if w.weekday == index])
            for index, name in enumerate(WEEKDAY_NAMES)
        ],
        weekdays=[
            (str(index), name) for index, name in enumerate(WEEKDAY_NAMES)
        ],
        values=values or {"weekday": "", "start": "", "end": ""},
        errors=errors or {},
    )


@bp.route("/sprechzeiten", methods=["GET", "POST"])
@requires(Permission.CALENDAR_WRITE)
def office_hours() -> str | Response:
    """
    Show and extend the office hours of a doctor (D07, US-12 AK 5).

    input arguments:
    - none (parameter arzt; form fields weekday, start, end)
    dependencies:
    - CalendarService.add_office_hour
    output arguments:
    The page, or a redirect to it after saving
    """
    doctors = services().calendar.doctors()
    doctor_id = _number(request.values.get("arzt"))
    if doctor_id not in [key for key, _ in doctors]:
        doctor_id = _default_doctor(doctors)
    if doctor_id is None:
        return render_template("office_hours.html", doctor_id=None, doctors=[])
    if request.method == "GET":
        return _office_hours_page(doctor_id)
    values = {
        key: request.form.get(key, "") for key in ("weekday", "start", "end")
    }
    try:
        services().calendar.add_office_hour(g.user.id, doctor_id, values)
    except ValidationError as failure:
        return _office_hours_page(doctor_id, values, failure.field_errors)
    flash(
        "Die Sprechzeit wurde gespeichert. Vereinbarte Termine bleiben "
        "unverändert.",
        "info",
    )
    return redirect(url_for("calendar.office_hours", arzt=doctor_id))


@bp.post("/sprechzeiten/<int:office_hour_id>/entfernen")
@requires(Permission.CALENDAR_WRITE)
def office_hour_remove(office_hour_id: int) -> Response:
    """
    Remove a window of office hours (US-12 AK 5, GR-30).

    input arguments:
    - office_hour_id: primary key of the window (form field arzt)
    dependencies:
    - CalendarService.remove_office_hour
    output arguments:
    Redirect to the office hours of the doctor
    """
    doctor_id = _number(request.form.get("arzt"))
    try:
        services().calendar.remove_office_hour(
            g.user.id, doctor_id or -1, office_hour_id
        )
    except NotFoundError:
        abort(404)
    flash(
        "Die Sprechzeit wurde entfernt. Vereinbarte Termine bleiben "
        "unverändert.",
        "info",
    )
    return redirect(url_for("calendar.office_hours", arzt=doctor_id))


@register_bp.get("")
@requires(Permission.CALENDAR_READ)
def register(patient_id: int) -> str:
    """
    Show the appointments of a record (register of D04).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - CalendarService.register (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        opened = services().calendar.register(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "record_appointments.html", record=opened.header, register=opened
    )
