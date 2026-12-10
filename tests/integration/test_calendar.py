"""Tests of office hours, appointments and calendar (US-12, US-13)."""

import json
import threading

from sqlalchemy import select

from praxisrecall.domain.appointments import AppointmentStatus
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    AccessLogEntry,
    Appointment,
    ChangeRecord,
    Patient,
    UserAccount,
)

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}
#: Wednesday after the start of the test clock (Tuesday, 1 December 2026).
WEDNESDAY = "02.12.2026"
OVERLAP = "Überschneidung mit „Kontrolle · Berger“, 09:00–09:20 Uhr."


def ids(services):
    """Return the keys of Dr. Keller and of the first patient."""
    with services.database.unit_of_work() as uow:
        doctor = uow.session.scalar(
            select(UserAccount.id).where(
                UserAccount.username == "sabine.keller"
            )
        )
        patient = uow.session.scalar(select(Patient.id))
    return doctor, patient


def prepare(web, services, office_hours=True):
    """Log in as doctor, create Anna Berger and office hours on Wednesday."""
    web.login("sabine.keller")
    web.post("/patienten/neu", ANNA)
    doctor, patient = ids(services)
    if office_hours:
        web.post(
            "/kalender/sprechzeiten",
            {"arzt": doctor, "weekday": "2", "start": "08:00", "end": "12:00"},
        )
    return doctor, patient


def book(web, doctor, patient, start="09:00", minutes="20", **changes):
    """Send the booking dialog D08."""
    form = {
        "patient_id": patient,
        "doctor_id": doctor,
        "appointment_date": WEDNESDAY,
        "start_time": start,
        "minutes": minutes,
        "kind": "follow_up",
        **changes,
    }
    return web.post("/kalender/termin/neu", form)


def stored(services):
    """Return the stored appointments in order."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalars(
            select(Appointment).order_by(Appointment.id)
        ).all()


def page(web, url, **query):
    """Return a page as text."""
    return web.client.get(url, query_string=query).get_data(as_text=True)


def week(web, doctor):
    """Return the week view of the test week."""
    return page(
        web, "/kalender", ansicht="woche", datum="2026-12-02", arzt=doctor
    )


def test_office_hours_are_added_and_removed(web, services):
    """MFA and doctors maintain office hours (US-12 AK 5, table 6)."""
    web.login("laura.weber")
    doctor, _ = ids(services)
    for start, end in (("08:00", "12:00"), ("14:00", "17:00")):
        web.post(
            "/kalender/sprechzeiten",
            {"arzt": doctor, "weekday": "2", "start": start, "end": end},
        )
    hours = page(web, "/kalender/sprechzeiten", arzt=doctor)
    assert "08:00–12:00" in hours
    assert "14:00–17:00" in hours
    overlap = web.post(
        "/kalender/sprechzeiten",
        {"arzt": doctor, "weekday": "2", "start": "11:00", "end": "15:00"},
    ).get_data(as_text=True)
    assert "Bitte die Sprechzeiten prüfen." in overlap
    window = hours.split("/kalender/sprechzeiten/")[1].split("/entfernen")[0]
    web.post(f"/kalender/sprechzeiten/{window}/entfernen", {"arzt": doctor})
    assert "08:00–12:00" not in page(
        web, "/kalender/sprechzeiten", arzt=doctor
    )


def test_booking_shows_the_appointment_in_the_calendar(web, services):
    """Patient, doctor, day, time, duration and kind (US-12 AK 1)."""
    doctor, patient = prepare(web, services)
    response = book(web, doctor, patient)
    assert response.status_code == 302
    assert "datum=2026-12-02" in response.headers["Location"]
    calendar = week(web, doctor)
    for text in ("09:00–09:20", "Kontrolle", "Berger, Anna"):
        assert text in calendar
    assert "Der Termin wurde gespeichert" in calendar
    entry = stored(services)[0]
    assert (entry.duration_minutes, entry.status) == (
        20,
        AppointmentStatus.PLANNED,
    )
    with services.database.unit_of_work() as uow:
        action = uow.session.scalar(
            select(AccessLogEntry.action)
            .where(AccessLogEntry.patient_id == patient)
            .order_by(AccessLogEntry.id.desc())
        )
        record = uow.session.scalar(
            select(ChangeRecord).where(
                ChangeRecord.entity_type == "appointment"
            )
        )
    assert action == AccessAction.APPOINTMENT_CREATED
    assert json.loads(record.new_content)["kind"] == "follow_up"


def test_overlap_names_the_appointment_and_suggests_a_window(web, services):
    """Overlaps are rejected with hint and suggestion (US-12 AK 2)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    rejected = book(web, doctor, patient, start="09:10", minutes="15")
    text = rejected.get_data(as_text=True)
    assert rejected.status_code == 200
    assert OVERLAP in text
    assert "09:20–09:35" in text
    assert 'class="timeline"' in text
    assert 'value="09:10"' in text
    assert len(stored(services)) == 1


def test_appointment_may_begin_when_another_ends(web, services):
    """Touching appointments do not overlap (specification 3.2)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    assert book(web, doctor, patient, start="09:20").status_code == 302
    assert len(stored(services)) == 2


def test_suggestion_is_taken_over_with_one_click(web, services):
    """The suggested window fills the beginning (figure 6)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    page_text = book(
        web,
        doctor,
        patient,
        start="09:10",
        aktion="vorschlag",
        vorschlag="09:20",
    ).get_data(as_text=True)
    assert 'value="09:20"' in page_text
    assert len(stored(services)) == 1


def test_taken_over_suggestion_still_warns_before_discarding(web, services):
    """After a submit the dialog counts as changed (AE-20)."""
    doctor, patient = prepare(web, services)
    initial = page(web, "/kalender/termin/neu", patient=patient, fest="1")
    assert "data-unsaved-warning>" in initial
    book(web, doctor, patient)
    for extra in (
        {"aktion": "vorschlag", "vorschlag": "09:20"},
        {"aktion": "suchen", "patient_suche": "Berger"},
    ):
        page_text = book(
            web, doctor, patient, start="09:10", **extra
        ).get_data(as_text=True)
        assert "data-unsaved>" in page_text


def test_changed_office_hours_keep_booked_appointments(web, services):
    """Office hours only restrict future bookings (US-12 AK 5, GR-30)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    hours = page(web, "/kalender/sprechzeiten", arzt=doctor)
    window = hours.split("/kalender/sprechzeiten/")[1].split("/entfernen")[0]
    web.post(f"/kalender/sprechzeiten/{window}/entfernen", {"arzt": doctor})
    statuses = [entry.status for entry in stored(services)]
    assert statuses == [AppointmentStatus.PLANNED]
    assert "09:00–09:20" in week(web, doctor)
    assert book(web, doctor, patient, start="10:00").status_code == 200
    assert len(stored(services)) == 1


def test_dialog_proposes_a_duration_per_kind(web, services):
    """A preset kind brings its proposed duration (AE-26)."""
    _, patient = prepare(web, services)
    page_text = page(
        web, "/kalender/termin/neu", patient=patient, terminart="checkup"
    )
    assert '<option value="30" selected>' in page_text
    assert '"vaccination": 15' in page_text


def test_appointments_lie_within_office_hours(web, services):
    """Appointments outside office hours are rejected (US-12 AK 4)."""
    doctor, patient = prepare(web, services)
    late = book(web, doctor, patient, start="11:50", minutes="15")
    assert "außerhalb der Sprechzeiten" in late.get_data(as_text=True)
    thursday = book(web, doctor, patient, appointment_date="03.12.2026")
    assert "an diesem Tag keine Sprechzeit" in thursday.get_data(as_text=True)
    assert stored(services) == []


def test_no_appointments_without_office_hours(web, services):
    """Without office hours no booking is possible (US-12 AK 6, GR-31)."""
    doctor, patient = prepare(web, services, office_hours=False)
    rejected = book(web, doctor, patient).get_data(as_text=True)
    assert "keine Sprechzeiten hinterlegt" in rejected
    assert "keine Sprechzeiten hinterlegt" in week(web, doctor)
    assert stored(services) == []


def test_new_appointments_begin_in_the_future(web, services):
    """New appointments begin in the future (GR-14)."""
    doctor, patient = prepare(web, services)
    past = book(web, doctor, patient, appointment_date="30.11.2026")
    assert (
        '<p class="field-error" id="appointment_date-fehler">'
        "Das Datum darf nicht in der Vergangenheit liegen.</p>"
    ) in past.get_data(as_text=True)
    earlier = book(
        web, doctor, patient, start="07:00", appointment_date="01.12.2026"
    )
    assert (
        '<p class="field-error" id="start_time-fehler">'
        "Der Termin muss in der Zukunft beginnen.</p>"
    ) in earlier.get_data(as_text=True)
    odd = book(web, doctor, patient, minutes="7")
    assert "5-Minuten-Schritten" in odd.get_data(as_text=True)


def test_parallel_bookings_store_exactly_one(app, web, services):
    """Two workstations, one period: exactly one booking (US-12 AK 3)."""
    doctor, patient = prepare(web, services)
    second = type(web)(app.test_client())
    second.login("laura.weber")
    barrier = threading.Barrier(2)
    results = []

    def attempt(session):
        session.token()
        barrier.wait()
        results.append(book(session, doctor, patient).status_code)

    threads = [
        threading.Thread(target=attempt, args=(session,))
        for session in (web, second)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [200, 302]
    assert len(stored(services)) == 1


def test_cancelled_appointment_frees_the_period(web, services):
    """Cancelling keeps the appointment and frees the period (AK 7)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    entry = stored(services)[0]
    web.post(
        f"/kalender/termin/{entry.id}/absagen", {"version": entry.version}
    )
    assert stored(services)[0].status is AppointmentStatus.CANCELLED
    assert "(abgesagt)" in week(web, doctor)
    assert book(web, doctor, patient).status_code == 302
    assert len(stored(services)) == 2


def test_completion_from_the_day_of_the_appointment(web, services, clock):
    """Completing is possible from the appointment's day (Ä-17)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    entry = stored(services)[0]
    url = f"/kalender/termin/{entry.id}/abschliessen"
    early = web.post(url, {"version": entry.version})
    assert early.status_code == 302
    assert stored(services)[0].status is AppointmentStatus.PLANNED
    clock.advance(hours=24)
    web.login("sabine.keller")
    web.post(url, {"version": entry.version})
    assert stored(services)[0].status is AppointmentStatus.COMPLETED


def test_outdated_calendar_cannot_cancel(web, services):
    """A change based on an old state is rejected (GR-08)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    entry = stored(services)[0]
    web.post(
        f"/kalender/termin/{entry.id}/absagen", {"version": entry.version}
    )
    response = web.post(
        f"/kalender/termin/{entry.id}/absagen", {"version": entry.version}
    )
    assert response.status_code == 302
    calendar = week(web, doctor)
    assert "zwischenzeitlich" in calendar or "bereits abgesagt" in calendar


def test_appointments_are_never_deleted(app):
    """No route deletes an appointment (GR-17)."""
    for rule in app.url_map.iter_rules():
        if "termin" in rule.rule:
            assert "DELETE" not in rule.methods
            assert "loesch" not in rule.rule


def test_update_shows_changes_of_other_workstations(app, web, services):
    """The table delivered for the update shows new bookings (AK 3)."""
    doctor, patient = prepare(web, services)
    other = type(web)(app.test_client())
    other.login("laura.weber")
    query = {"ansicht": "woche", "datum": "2026-12-02", "arzt": doctor}
    before = page(other, "/kalender/raster", **query)
    assert "Berger, Anna" not in before
    book(web, doctor, patient)
    after = page(other, "/kalender/raster", **query)
    assert "Berger, Anna" in after
    assert 'id="kalender-raster"' in after
    assert "<html" not in after


def test_update_does_not_extend_the_session(web, services, clock):
    """The automatic update is no activity (US-13 AK 4, NFA-05)."""
    prepare(web, services)
    web.client.get("/kalender")
    clock.advance(minutes=10)
    assert web.client.get("/kalender/raster").status_code == 200
    clock.advance(minutes=6)
    assert (
        web.client.get("/kalender").headers["Location"].endswith("/anmelden")
    )


def test_calendar_filters_by_doctor(web, services):
    """Day view shows all doctors, filterable (US-13 AK 1)."""
    services.users.create_account(
        _admin(services),
        "Dr.",
        "Paul",
        "Huber",
        Role.DOCTOR,
        "Initial-Passwort-1",
    )
    doctor, _ = prepare(web, services)
    day = page(web, "/kalender", ansicht="tag", datum="2026-12-02")
    assert "Dr. Sabine Keller</th>" in day
    assert "Dr. Paul Huber</th>" in day
    filtered = page(
        web, "/kalender", ansicht="tag", datum="2026-12-02", arzt=doctor
    )
    assert "Dr. Paul Huber</th>" not in filtered
    assert "keine Sprechzeiten hinterlegt" in day
    assert '<span class="cal-label">Keine Sprechzeit</span>' in day
    assert "data-auto-submit>" in day


def _admin(services):
    """Return the key of the administration test account."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(UserAccount.id).where(
                UserAccount.username == "thomas.brandt"
            )
        )


def test_breaks_and_times_without_office_hours_are_named(web, services):
    """Free time, breaks and closed time differ (D07, NFA-13)."""
    doctor, _ = prepare(web, services)
    web.post(
        "/kalender/sprechzeiten",
        {"arzt": doctor, "weekday": "2", "start": "14:00", "end": "17:00"},
    )
    calendar = week(web, doctor)
    assert '<span class="cal-label">Pause</span>' in calendar
    assert '<span class="cal-label">Keine Sprechzeit</span>' in calendar
    for name in ("Sprechzeit", "Pause", "Keine Sprechzeit", "Vergangen"):
        assert f'aria-hidden="true"></span>{name}</li>' in calendar
    hours = page(web, "/kalender/sprechzeiten", arzt=doctor)
    assert "data-auto-submit>" in hours


def test_kinds_are_shown_with_colour_and_text(web, services):
    """Kinds of appointment differ by colour and text (US-13 AK 2)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    calendar = week(web, doctor)
    for label in ("Akutsprechstunde", "Check-up", "Impfung", "Kontrolle"):
        assert label in calendar
    assert "cal-appt kind-follow_up" in calendar


def test_grid_shows_start_person_and_kind_compactly(web, services, clock):
    """Short appointments take one line, completed ones a tick (Ä-36)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    book(web, doctor, patient, start="10:00", minutes="10", kind="acute")
    calendar = week(web, doctor)
    assert "cal-appt kind-follow_up appt-long" in calendar
    assert "cal-appt kind-acute appt-short" in calendar
    assert 'title="09:00–09:20 Uhr · Kontrolle · Berger, Anna"' in calendar
    assert (
        '<span class="appt-time">10:00<span class="visually-hidden">'
        " bis 10:10 Uhr</span></span>"
    ) in calendar
    assert '<span class="name-full">Berger, Anna</span>' in calendar
    assert '<span class="name-compact">Berger, A.</span>' in calendar
    assert '<span class="appt-kind">Akut</span>' in calendar
    assert "</svg></span>Abgeschlossen</li>" in calendar
    first = stored(services)[0]
    clock.advance(hours=24)
    web.login("sabine.keller")
    web.post(
        f"/kalender/termin/{first.id}/abschliessen", {"version": first.version}
    )
    calendar = week(web, doctor)
    assert "kind-follow_up appt-long is-completed" in calendar
    assert "Kontrolle · Berger, Anna · abgeschlossen" in calendar
    assert '<span class="visually-hidden">, abgeschlossen</span>' in calendar


def test_record_lists_the_appointments(web, services):
    """The register Termine lists appointments; access is logged."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    register = page(web, f"/patienten/{patient}/termine")
    assert "Geplante Termine" in register
    assert "09:00–09:20" in register
    with services.database.unit_of_work() as uow:
        actions = list(
            uow.session.scalars(
                select(AccessLogEntry.action).where(
                    AccessLogEntry.patient_id == patient
                )
            )
        )
    assert AccessAction.VIEWED_APPOINTMENTS in actions


def test_booking_from_the_record_presets_the_patient(web, services):
    """From the record the patient is preset and read-only."""
    _, patient = prepare(web, services)
    dialog = page(web, "/kalender/termin/neu", patient=patient, fest=1)
    assert "Berger, Anna (geb. 12.04.1968)" in dialog
    assert "Andere Person wählen" not in dialog
    assert 'class="side-panel"' in dialog


def test_patient_search_in_the_booking_dialog(web, services):
    """In the calendar the patient is searched in the dialog."""
    prepare(web, services)
    found = web.post(
        "/kalender/termin/neu", {"aktion": "suchen", "patient_suche": "berg"}
    ).get_data(as_text=True)
    assert 'type="radio" name="patient_id"' in found
    assert "Berger, Anna" in found


def test_start_page_lists_todays_appointments(web, services, clock):
    """The start page shows the appointments of the day (D02)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    clock.advance(hours=22)
    web.login("sabine.keller")
    start = page(web, "/")
    assert "Berger, Anna" in start
    assert "09:00–09:20" in start


def test_export_contains_the_appointments(web, services):
    """The export contains the appointments (US-20 AK 1)."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    content = json.loads(web.post(f"/patienten/{patient}/export").get_data())
    appointment = content["termine"][0]
    assert appointment["dauerMinuten"] == 20
    assert appointment["terminart"] == "Kontrolle"
    assert appointment["status"] == "geplant"
    assert appointment["behandelnd"] == "Dr. Sabine Keller"
    assert "T09:00:00" in appointment["beginn"]


def test_history_shows_changes_of_appointments(web, services):
    """Cancelling appears in the change history of the record."""
    doctor, patient = prepare(web, services)
    book(web, doctor, patient)
    entry = stored(services)[0]
    web.post(
        f"/kalender/termin/{entry.id}/absagen", {"version": entry.version}
    )
    history = page(web, f"/patienten/{patient}/historie")
    assert "Termin: Kontrolle am 02.12.2026, 09:00 Uhr" in history
    assert "abgesagt" in history


def test_administration_has_no_calendar_access(web):
    """The administration has no access to the calendar (table 7)."""
    web.login("thomas.brandt")
    for url in ("/kalender", "/kalender/sprechzeiten", "/kalender/termin/neu"):
        assert web.client.get(url).status_code == 403
