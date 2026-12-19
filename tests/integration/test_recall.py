"""Tests of recall check, due measures and rules (US-14 to US-16)."""

import threading

from sqlalchemy import func, select

from praxisrecall.domain.appointments import AppointmentKind, AppointmentStatus
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.recall import HintKind, HintStatus
from praxisrecall.persistence.models import (
    AccessLogEntry,
    Appointment,
    ChangeRecord,
    Patient,
    RecallHint,
    RecallRule,
    UserAccount,
)
from praxisrecall.services import recall_service
from tests.conftest import WebSession
from tests.integration.test_conflicts import comparison

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}
JONAS = {
    "first_name": "Jonas",
    "last_name": "Krüger",
    "birth_date": "05.01.1992",
    "sex": "male",
    "insurance_type": "statutory",
    "insurance_number": "B123456789",
}
DIABETES = {
    "icd10_code": "E11.9",
    "designation": "Diabetes mellitus Typ 2",
    "kind": "chronic",
    "diagnosed_on": "03.03.2019",
}
#: Wednesday after the start of the test clock (Tuesday, 1 December 2026).
WEDNESDAY = "02.12.2026"


def page(web, url, **query):
    """Return a page as text."""
    return web.client.get(url, query_string=query).get_data(as_text=True)


def switch(web, username):
    """Log out and log in with another test account."""
    web.post("/abmelden")
    web.login(username)


def key_of(services, model, **where):
    """Return the primary key of the first entry matching the filters."""
    with services.database.unit_of_work() as uow:
        query = select(model.id)
        for name, value in where.items():
            query = query.where(getattr(model, name) == value)
        return uow.session.scalar(query.order_by(model.id))


def prepare(web, services):
    """Log in as doctor and create Anna Berger and Jonas Krüger."""
    web.login("sabine.keller")
    web.post("/patienten/neu", ANNA)
    web.post("/patienten/neu", JONAS)
    return (
        key_of(services, Patient, last_name="Berger"),
        key_of(services, Patient, last_name="Krüger"),
    )


def hints(services, **where):
    """Return the stored hints, optionally filtered."""
    with services.database.unit_of_work() as uow:
        query = select(RecallHint).order_by(RecallHint.id)
        for name, value in where.items():
            query = query.where(getattr(RecallHint, name) == value)
        return uow.session.scalars(query).all()


def hint(services, patient_id, rule_id):
    """Return the hint of a person and a rule that is not closed."""
    found = [
        entry
        for entry in hints(services, patient_id=patient_id, rule_id=rule_id)
        if entry.status is not HintStatus.CLOSED
    ]
    assert len(found) <= 1
    return found[0] if found else None


def vaccinate(web, anna, performed_on, code="IMPF_TETANUS"):
    """Document a vaccination of Anna Berger given in the practice."""
    return web.post(
        f"/patienten/{anna}/impfungen/neu",
        {
            "measure_code": code,
            "vaccine": "Td-Impfstoff",
            "performed_on": performed_on,
            "batch_number": "AB1234",
            "vaccinated_by": "1",
            "external_source": "",
        },
    )


def test_standard_rules_are_delivered(services):
    """RR-01 to RR-05 exist after the first start (table 3)."""
    with services.database.unit_of_work() as uow:
        rules = uow.session.scalars(
            select(RecallRule).order_by(RecallRule.id)
        ).all()
    assert [rule.key for rule in rules] == [
        "RR-01",
        "RR-02",
        "RR-03",
        "RR-04",
        "RR-05",
    ]
    assert all(rule.active for rule in rules)
    assert services.rules.ensure_standard_rules() is False


def test_overview_lists_due_measures_with_reason(web, services):
    """Overdue and incomplete hints with reason (US-14 AK 2, 3)."""
    anna, jonas = prepare(web, services)
    listing = page(web, "/faelligkeiten")
    assert "Berger, Anna" in listing
    assert "Gesundheitsuntersuchung" in listing
    assert "Kein Check-up dokumentiert; fällig ab 35 Jahren" in listing
    assert "Keine Impfung dokumentiert. Impfpass prüfen und nachtragen." in (
        listing
    )
    assert "5 aktive Regeln" in listing
    assert "Vorlauf 30 Tage" in listing
    checkup = hint(services, anna, 2)
    assert (checkup.kind, checkup.status) == (
        HintKind.OVERDUE,
        HintStatus.OPEN,
    )
    assert hint(services, jonas, 1).kind is HintKind.OVERDUE
    assert hint(services, jonas, 3).kind is HintKind.INCOMPLETE
    assert hint(services, jonas, 2) is None


def test_distance_and_filters(web, services):
    """Distance to the day and categories with numbers (GR-27, AK 1, 5)."""
    anna, _ = prepare(web, services)
    vaccinate(web, anna, "12.03.2015")
    listing = page(web, "/faelligkeiten")
    assert "seit 20 Monaten" in listing
    assert "Letzte Impfung 12.03.2015, Intervall 120 Monate" in listing
    overdue = page(web, "/faelligkeiten", filter="ueberfaellig")
    assert "Tetanus-Auffrischimpfung" in overdue
    incomplete = page(web, "/faelligkeiten", filter="unvollstaendig")
    assert "Krüger, Jonas" in incomplete
    assert "Berger, Anna" not in incomplete
    week = page(web, "/faelligkeiten", filter="woche")
    assert "In dieser Kategorie gibt es zurzeit keine Hinweise." in week


def test_navigation_shows_overdue_hints(web, services):
    """The navigation counts open overdue hints (GR-28, US-14 AK 5)."""
    prepare(web, services)
    page(web, "/faelligkeiten")
    start = page(web, "/")
    assert '<span class="visually-hidden">, überfällig: </span>2</span>' in (
        start
    )
    assert "Fällige Maßnahmen" in start
    switch(web, "thomas.brandt")
    assert "überfällig: " not in page(web, "/")


def test_due_list_is_logged_and_needs_permission(web, services):
    """MFA may open D09; the administration may not (table 7)."""
    prepare(web, services)
    switch(web, "laura.weber")
    assert web.client.get("/faelligkeiten").status_code == 200
    with services.database.unit_of_work() as uow:
        actions = uow.session.scalars(select(AccessLogEntry.action)).all()
    assert AccessAction.VIEWED_DUE_LIST in actions
    switch(web, "thomas.brandt")
    assert web.client.get("/faelligkeiten").status_code == 403


def test_record_begins_with_due_measures(web, services):
    """Opening a record checks the person; D04 lists hints (US-05)."""
    web.login("sabine.keller")
    web.post("/patienten/neu", ANNA)
    anna = key_of(services, Patient, last_name="Berger")
    assert hints(services) == []
    overview = page(web, f"/patienten/{anna}")
    assert "Fällige Maßnahmen" in overview
    assert "RR-02" in overview
    assert "RR-03" in overview
    assert "Impfung nachtragen" in overview
    assert len(hints(services, patient_id=anna)) == 2


def test_documented_measure_closes_the_hint(web, services):
    """After saving a vaccination the check runs again (GR-12)."""
    anna, _ = prepare(web, services)
    page(web, f"/patienten/{anna}")
    assert hint(services, anna, 3).kind is HintKind.INCOMPLETE
    assert vaccinate(web, anna, "01.12.2026").status_code == 302
    assert hint(services, anna, 3) is None
    closed = hints(services, patient_id=anna, rule_id=3)
    assert closed[0].status is HintStatus.CLOSED
    assert closed[0].closed_at is not None


def test_documented_examination_moves_the_due_date(web, services):
    """After saving an examination the next due date follows (US-11 AK 2)."""
    anna, _ = prepare(web, services)
    page(web, "/faelligkeiten")
    assert hint(services, anna, 2).kind is HintKind.OVERDUE
    response = web.post(
        f"/patienten/{anna}/vorsorge/neu",
        {
            "measure_code": "VORS_CHECKUP",
            "performed_on": "15.12.2023",
            "result": "Unauffällig",
        },
    )
    assert response.status_code == 302
    moved = hint(services, anna, 2)
    assert (moved.kind, str(moved.due_on)) == (HintKind.DUE, "2026-12-15")
    assert "Letzter Check-up 15.12.2023, Intervall 36 Monate" in (
        page(web, "/faelligkeiten", filter="monat")
    )


def test_diagnosis_rule_starts_with_the_diagnosis(web, services):
    """Diabetes control is due from diagnosis plus interval (RR-05)."""
    anna, _ = prepare(web, services)
    web.post(f"/patienten/{anna}/diagnosen/neu", DIABETES)
    control = hint(services, anna, 5)
    assert control.kind is HintKind.OVERDUE
    assert str(control.due_on) == "2019-06-03"
    assert "Diagnose E11.9 seit 03.03.2019" in control.reason


def test_repeated_checks_keep_one_hint(web, services):
    """Checks update hints instead of adding new ones (GR-33)."""
    anna, _ = prepare(web, services)
    for _ in range(3):
        page(web, "/faelligkeiten")
        page(web, f"/patienten/{anna}")
    assert len(hints(services, patient_id=anna)) == 2


def test_parallel_checks_create_no_duplicates(app, web, services):
    """Two workstations opening D09 at once store each hint once."""
    prepare(web, services)
    sessions = [WebSession(app.test_client()) for _ in range(2)]
    for session in sessions:
        session.login("laura.weber")
    barrier = threading.Barrier(2)
    results = []

    def open_list(session):
        barrier.wait()
        results.append(session.client.get("/faelligkeiten").status_code)

    threads = [
        threading.Thread(target=open_list, args=(session,))
        for session in sessions
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == [200, 200]
    with services.database.unit_of_work() as uow:
        duplicates = uow.session.execute(
            select(RecallHint.patient_id, RecallHint.rule_id)
            .where(RecallHint.status != HintStatus.CLOSED)
            .group_by(RecallHint.patient_id, RecallHint.rule_id)
            .having(func.count() > 1)
        ).all()
    assert duplicates == []


def office_hours(web, services):
    """Enter office hours of Dr. Keller on Wednesday morning."""
    doctor = key_of(services, UserAccount, username="sabine.keller")
    web.post(
        "/kalender/sprechzeiten",
        {"arzt": doctor, "weekday": "2", "start": "08:00", "end": "12:00"},
    )
    return doctor


def book_from_hint(web, doctor, hint_id, **changes):
    """Send D08 opened from a hint (US-15)."""
    return web.post(
        "/kalender/termin/neu",
        {
            "hinweis": str(hint_id),
            "zurueck": "faelligkeiten",
            "filter": "ueberfaellig",
            "doctor_id": doctor,
            "appointment_date": WEDNESDAY,
            "start_time": "09:00",
            "minutes": "30",
            "kind": "checkup",
            **changes,
        },
    )


def test_appointment_from_hint_plans_it(web, services):
    """Person and kind preset; the hint is planned (US-15 AK 1 to 3)."""
    anna, _ = prepare(web, services)
    doctor = office_hours(web, services)
    page(web, "/faelligkeiten")
    checkup = hint(services, anna, 2)
    dialog = page(
        web,
        "/kalender/termin/neu",
        hinweis=checkup.id,
        zurueck="faelligkeiten",
    )
    assert "Aus dem Hinweis <strong>Gesundheitsuntersuchung</strong>" in dialog
    assert '<input type="hidden" name="kind" value="checkup">' in dialog
    assert "Berger, Anna" in dialog
    conflict = book_from_hint(web, doctor, checkup.id, start_time="12:30")
    assert conflict.status_code == 200
    response = book_from_hint(web, doctor, checkup.id, kind="acute")
    assert response.status_code == 302
    assert response.location.endswith("/faelligkeiten?filter=ueberfaellig")
    planned = hint(services, anna, 2)
    assert planned.status is HintStatus.PLANNED
    with services.database.unit_of_work() as uow:
        appointment = uow.session.get(Appointment, planned.appointment_id)
        assert appointment.kind is AppointmentKind.CHECKUP
        assert appointment.patient_id == anna
    listing = page(web, "/faelligkeiten", filter="eingeplant")
    assert "Gesundheitsuntersuchung" in listing
    assert "02.12. · 09:00" in listing
    assert "überfällig: </span>1<" in page(web, "/")


def test_cancelled_appointment_reopens_the_hint(web, services):
    """A cancelled appointment makes the hint open again (GR-23)."""
    anna, _ = prepare(web, services)
    doctor = office_hours(web, services)
    page(web, "/faelligkeiten")
    checkup = hint(services, anna, 2)
    book_from_hint(web, doctor, checkup.id)
    appointment = hint(services, anna, 2).appointment_id
    web.post(f"/kalender/termin/{appointment}/absagen", {"version": "1"})
    reopened = hint(services, anna, 2)
    assert reopened.id == checkup.id
    assert reopened.status is HintStatus.OPEN
    assert reopened.appointment_id is None
    with services.database.unit_of_work() as uow:
        stored = uow.session.get(Appointment, appointment)
        assert stored.status is AppointmentStatus.CANCELLED


def test_planned_hint_cannot_be_booked_twice(web, services):
    """A hint that is planned offers no second booking."""
    anna, _ = prepare(web, services)
    doctor = office_hours(web, services)
    page(web, "/faelligkeiten")
    checkup = hint(services, anna, 2)
    book_from_hint(web, doctor, checkup.id)
    response = web.client.get(
        "/kalender/termin/neu",
        query_string={"hinweis": checkup.id, "zurueck": "faelligkeiten"},
    )
    assert response.status_code == 302
    assert "/faelligkeiten" in response.location
    assert "bereits eingeplant oder erledigt" in page(web, "/faelligkeiten")


def rule_form(**changes):
    """Return the form values of RR-03 as delivered."""
    return {
        "name": "Tetanus-Auffrischimpfung",
        "measure_code": "IMPF_TETANUS",
        "min_age": "18",
        "max_age": "",
        "sex": "",
        "icd10_prefix": "",
        "interval_months": "120",
        "appointment_kind": "vaccination",
        "active": "1",
        "version": "1",
        **changes,
    }


def test_rule_administration_needs_its_permission(web, services):
    """Only the administration maintains rules (table 7)."""
    web.login("sabine.keller")
    assert web.client.get("/verwaltung/regeln").status_code == 403
    switch(web, "laura.weber")
    assert web.client.get("/verwaltung/regeln/3").status_code == 403
    switch(web, "thomas.brandt")
    rules = page(web, "/verwaltung/regeln")
    for key in ("RR-01", "RR-02", "RR-03", "RR-04", "RR-05"):
        assert key in rules
    assert "seit Auslieferung unverändert" in rules
    assert "Recall-Regeln" in page(web, "/")


def test_rule_page_shows_sentence_and_preview(web, services):
    """Sentence and numbers of affected persons (D12)."""
    prepare(web, services)
    switch(web, "thomas.brandt")
    rule = page(web, "/verwaltung/regeln/3")
    assert "<code>IMPF_TETANUS</code>" in rule
    assert "Fehlt eine Vorimpfung" in rule
    assert '<span class="preview-number">2</span> Personen betroffen' in rule
    assert "Berger" not in rule
    preview = web.post(
        "/verwaltung/regeln/3",
        rule_form(min_age="60", aktion="vorschau"),
    ).get_data(as_text=True)
    assert '<span class="preview-number">0</span> Personen betroffen' in (
        preview
    )
    assert "Berechnet für die eingegebenen Werte." in preview
    with services.database.unit_of_work() as uow:
        assert uow.session.get(RecallRule, 3).min_age == 18


def test_rule_change_is_logged_and_takes_effect(web, services):
    """Deactivated rules create no hints; changes are logged (AK 2–4)."""
    anna, _ = prepare(web, services)
    page(web, "/faelligkeiten")
    assert hint(services, anna, 3) is not None
    switch(web, "thomas.brandt")
    response = web.post("/verwaltung/regeln/3", rule_form(active=""))
    assert response.status_code == 302
    assert hint(services, anna, 3) is None
    with services.database.unit_of_work() as uow:
        records = uow.session.scalars(
            select(ChangeRecord).where(
                ChangeRecord.entity_type == "recall_rule"
            )
        ).all()
    assert [record.entity_id for record in records] == [3]
    detail = page(web, "/verwaltung/regeln/3")
    assert "Regel aktiv: ja → nein" in detail
    assert "Thomas Brandt" in detail
    assert "deaktiviert" in page(web, "/verwaltung/regeln")


def test_rule_validation_and_concurrent_change(web, services):
    """Limits are checked (GR-24); outdated forms are rejected (GR-08)."""
    web.login("thomas.brandt")
    invalid = web.post(
        "/verwaltung/regeln/3", rule_form(min_age="40", max_age="30")
    ).get_data(as_text=True)
    assert "Bitte die Altersgrenzen bzw. das Intervall prüfen." in invalid
    web.post("/verwaltung/regeln/3", rule_form(interval_months="60"))
    response = web.post(
        "/verwaltung/regeln/3", rule_form(interval_months="90", active="")
    )
    outdated = response.get_data(as_text=True)
    assert "zwischenzeitlich" in outdated
    assert comparison(response) == [
        ("Intervall in Monaten", "60", "90"),
        ("Regel aktiv", "ja", "nein"),
    ]
    with services.database.unit_of_work() as uow:
        assert uow.session.get(RecallRule, 3).interval_months == 60


def test_new_rule_gets_the_next_identifier(web, services):
    """New rules are numbered after the standard rules (US-16 AK 1)."""
    web.login("thomas.brandt")
    response = web.post(
        "/verwaltung/regeln/neu",
        rule_form(
            name="Mammographie-Screening",
            measure_code="VORS_MAMMO",
            min_age="50",
            max_age="75",
            sex="female",
            interval_months="24",
            appointment_kind="prevention",
            due_without_prior_event="1",
        ),
    )
    assert response.status_code == 302
    assert "RR-06" in page(web, "/verwaltung/regeln")
    assert "50–75 Jahre, weiblich" in page(web, "/verwaltung/regeln")


def test_codes_of_new_rules_are_offered_and_named(web, services):
    """New codes of the administration reach forms and records (Ä-27)."""
    anna, _ = prepare(web, services)
    switch(web, "thomas.brandt")
    fsme = rule_form(
        name="FSME-Auffrischimpfung",
        measure_code="IMPF_FSME",
        interval_months="60",
    )
    assert web.post("/verwaltung/regeln/neu", fsme).status_code == 302
    option = '<option value="IMPF_FSME">FSME-Auffrischimpfung</option>'
    assert option in page(web, "/verwaltung/regeln/neu")
    switch(web, "laura.weber")
    assert option in page(web, f"/patienten/{anna}/impfungen/neu")
    vaccinate(web, anna, "15.06.2025", code="IMPF_FSME")
    assert "FSME-Auffrischimpfung" in page(web, f"/patienten/{anna}/impfungen")
    switch(web, "sabine.keller")
    assert "IMPF_FSME" not in page(web, f"/patienten/{anna}/vorsorge/neu")
    history = page(web, f"/patienten/{anna}/historie")
    assert "FSME-Auffrischimpfung (IMPF_FSME)" in history
    switch(web, "thomas.brandt")
    rule_id = key_of(services, RecallRule, measure_code="IMPF_FSME")
    web.post(f"/verwaltung/regeln/{rule_id}", {**fsme, "active": ""})
    switch(web, "laura.weber")
    assert "IMPF_FSME" not in page(web, f"/patienten/{anna}/impfungen/neu")
    assert "FSME-Auffrischimpfung" in page(web, f"/patienten/{anna}/impfungen")


def open_hints(services):
    """Return person, rule, status and due date of the open hints."""
    return sorted(
        (entry.patient_id, entry.rule_id, entry.status, entry.due_on)
        for entry in hints(services)
        if entry.status is not HintStatus.CLOSED
    )


def test_check_in_batches_covers_every_person(web, services, monkeypatch):
    """Batches of one person give the same hints as one batch (AE-41)."""
    anna, jonas = prepare(web, services)
    monkeypatch.setattr(recall_service, "CHECK_BATCH", 1)
    page(web, "/faelligkeiten")
    batched = open_hints(services)
    assert {anna, jonas} <= {entry[0] for entry in batched}
    monkeypatch.setattr(recall_service, "CHECK_BATCH", 500)
    page(web, "/faelligkeiten")
    assert open_hints(services) == batched


def test_check_without_persons_counts_the_rules(services, clock):
    """An empty practice still reports its active rules."""
    with services.database.unit_of_work() as uow:
        active = uow.session.scalar(
            select(func.count())
            .select_from(RecallRule)
            .where(RecallRule.active)
        )
    now = clock()
    result = services.recall.check_all(now.date(), now)
    assert result.active_rules == active > 0


def test_overviews_opened_together_share_one_check(services, clock):
    """Who opens D09 during a running check waits for it (AE-41)."""
    recall = services.recall
    running, release, calls = threading.Event(), threading.Event(), []
    original = recall._check_batches

    def slow_check(today, now):
        calls.append(now)
        running.set()
        release.wait(5)
        return original(today, now)

    recall._check_batches = slow_check
    now = clock()
    results = []
    leader = threading.Thread(
        target=lambda: results.append(recall.check_all(now.date(), now))
    )
    leader.start()
    running.wait(5)
    follower = threading.Thread(
        target=lambda: results.append(recall.check_all(now.date(), now))
    )
    follower.start()
    follower.join(0.2)
    assert follower.is_alive()
    release.set()
    leader.join(5)
    follower.join(5)
    assert len(calls) == 1
    assert len(results) == 2
    assert results[0] is results[1]


def test_failed_check_is_not_shared(services, clock):
    """If the running check fails, the waiting call checks itself."""
    recall = services.recall
    running, release, calls = threading.Event(), threading.Event(), []
    original = recall._check_batches

    def first_fails(today, now):
        calls.append(now)
        if len(calls) == 1:
            running.set()
            release.wait(5)
            raise RuntimeError("Prüfung abgebrochen")
        return original(today, now)

    recall._check_batches = first_fails
    now = clock()
    outcome = []

    def lead():
        try:
            recall.check_all(now.date(), now)
        except RuntimeError as error:
            outcome.append(str(error))

    leader = threading.Thread(target=lead)
    leader.start()
    running.wait(5)
    follower = threading.Thread(
        target=lambda: outcome.append(recall.check_all(now.date(), now))
    )
    follower.start()
    follower.join(0.2)
    release.set()
    leader.join(5)
    follower.join(5)
    assert len(calls) == 2
    assert outcome[0] == "Prüfung abgebrochen"
    assert outcome[1].active_rules > 0
