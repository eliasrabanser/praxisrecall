"""Tests of the synthetic test data (US-21)."""

import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from praxisrecall.config import Settings
from praxisrecall.domain.appointments import (
    AppointmentStatus,
    TimeSlot,
    fits_office_hours,
    overlaps,
    week_start,
)
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.family_history import FamilyCondition
from praxisrecall.domain.patients import age_on, is_valid_insurance_number
from praxisrecall.domain.recall import HintKind, HintStatus
from praxisrecall.domain.risk_factors import (
    RiskKind,
    course,
    since_last_day,
    since_start,
    status_text,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.models import (
    Appointment,
    ChangeRecord,
    Diagnosis,
    FamilyHistoryEntry,
    MeasureRefusal,
    OfficeHour,
    Patient,
    PreventiveExam,
    RecallHint,
    RiskFactor,
    UserAccount,
    Vaccination,
)
from praxisrecall.services.testdata_service import (
    TestDataService,
    public_holidays,
)
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY
from tests.conftest import FakeClock


@pytest.fixture
def generated(services, clock):
    """Create the test data of a first start on the test clock."""
    return TestDataService(services.database, clock).generate()


def scalars(services, query):
    """Return all results of a query."""
    with services.database.unit_of_work() as uow:
        return list(uow.session.scalars(query))


def local(moment: datetime) -> datetime:
    """Return a stored UTC point in time as local time without zone."""
    return to_local(moment).replace(tzinfo=None)


def test_persons_of_all_ages_with_records(generated, services, clock):
    """At least 50 persons with diagnoses, vaccinations, exams (AK 1)."""
    patients = scalars(services, select(Patient))
    assert len(patients) == generated.patients == 60
    today = local(clock()).date()
    ages = [age_on(patient.birth_date, today) for patient in patients]
    assert min(ages) < 18 and max(ages) >= 65
    with_entry = {
        model: {entry.patient_id for entry in scalars(services, select(model))}
        for model in (Diagnosis, Vaccination, PreventiveExam)
    }
    for model, persons in with_entry.items():
        assert len(persons) >= 20, model
    assert generated.entries > 300


def test_appointments_of_current_and_next_week(generated, services, clock):
    """Appointments fit office hours and never overlap (AK 2, GR-15/16)."""
    now = clock()
    today = local(now).date()
    monday = week_start(today)
    appointments = scalars(services, select(Appointment))
    weeks = {
        week_start(local(entry.starts_at).date()) for entry in appointments
    }
    assert {monday, monday + timedelta(weeks=1)} <= weeks
    hours = defaultdict(list)
    for row in scalars(services, select(OfficeHour)):
        hours[(row.doctor_id, row.weekday)].append(
            TimeSlot(row.starts, row.ends)
        )
    busy = defaultdict(list)
    for entry in appointments:
        start = local(entry.starts_at)
        end = start + timedelta(minutes=entry.duration_minutes)
        slots = hours[(entry.doctor_id, start.weekday())]
        assert fits_office_hours(start, end, slots)
        if entry.starts_at + timedelta(minutes=entry.duration_minutes) <= now:
            assert entry.status is not AppointmentStatus.PLANNED
        elif entry.starts_at > now:
            assert entry.status is not AppointmentStatus.COMPLETED
        if entry.status is AppointmentStatus.CANCELLED:
            continue
        for other_start, other_end in busy[entry.doctor_id]:
            assert not overlaps(start, end, other_start, other_end)
        busy[entry.doctor_id].append((start, end))
    upcoming = [
        entry
        for entry in appointments
        if entry.status is AppointmentStatus.PLANNED
        and local(entry.starts_at).date() >= monday + timedelta(weeks=1)
    ]
    assert len(upcoming) > 50


def test_due_overdue_and_planned_measures(generated, services, clock):
    """Due and overdue hints, some planned or declined (AK 3, US-31)."""
    assert generated.hints["überfällig"] >= 3
    assert generated.hints["fällig"] >= 3
    assert generated.hints["Daten unvollständig"] >= 1
    assert generated.hints["eingeplant"] >= 3
    assert generated.hints["abgelehnt"] >= 2
    with services.database.unit_of_work() as uow:
        planned = uow.session.scalars(
            select(RecallHint).where(RecallHint.status == HintStatus.PLANNED)
        )
        for hint in planned:
            booked = uow.session.get(Appointment, hint.appointment_id)
            assert booked.patient_id == hint.patient_id
            assert booked.kind is hint.rule.appointment_kind
            assert booked.status is AppointmentStatus.PLANNED
            assert booked.starts_at > clock()
            assert hint.kind is not HintKind.INCOMPLETE


def test_test_accounts_for_every_role(generated, services, web):
    """Every role has a test account; the staff fits the persona (AK 4)."""
    accounts = scalars(services, select(UserAccount))
    roles = {account.role for account in accounts if account.is_test_account}
    assert roles == set(Role)
    staff = {
        role: sorted(a.display_name for a in accounts if a.role is role)
        for role in Role
    }
    assert staff[Role.DOCTOR] == ["Dr. Miriam Lang", "Dr. Sabine Keller"]
    assert staff[Role.MEDICAL_ASSISTANT] == [
        "Jana Roth",
        "Laura Weber",
        "Selin Arslan",
    ]
    assert staff[Role.ADMINISTRATION] == ["Thomas Brandt"]
    for username, name in (
        ("miriam.lang", "Dr. Miriam Lang"),
        ("jana.roth", "Jana Roth"),
        ("selin.arslan", "Selin Arslan"),
    ):
        web.post("/abmelden")
        web.login(username)
        assert name in web.client.get("/").get_data(as_text=True)


def test_medical_assistants_share_the_front_desk(generated, services):
    """Bookings are documented by all three medical assistants."""
    assistants = scalars(
        services,
        select(UserAccount.id).where(
            UserAccount.role == Role.MEDICAL_ASSISTANT
        ),
    )
    booked_by = scalars(
        services,
        select(ChangeRecord.user_id).where(
            ChangeRecord.entity_type == "appointment",
            ChangeRecord.old_content.is_(None),
        ),
    )
    assert set(booked_by) == set(assistants)


@pytest.mark.parametrize(
    "start",
    [datetime(2026, 12, 1, 8, 0), datetime(2027, 6, 14, 13, 30)],
)
def test_data_follow_the_day_of_the_first_start(services, start):
    """Appointments and due dates fit any later day (AK 5)."""
    clock = FakeClock(start)
    summary = TestDataService(services.database, clock).generate(patients=50)
    today = local(start).date()
    appointments = scalars(services, select(Appointment))
    days = {local(entry.starts_at).date() for entry in appointments}
    assert any(week_start(day) == week_start(today) for day in days)
    following = week_start(today) + timedelta(weeks=1)
    assert any(week_start(day) == following for day in days)
    assert summary.hints["überfällig"] >= 3
    assert summary.hints["fällig"] >= 1
    exams = scalars(services, select(PreventiveExam.performed_on))
    assert max(exams) <= today


@pytest.mark.parametrize(
    ("start", "holidays"),
    [
        (
            datetime(2026, 12, 28, 10, 0),
            (date(2026, 12, 25), date(2027, 1, 1)),
        ),
        (datetime(2027, 3, 29, 9, 0), (date(2027, 3, 26), date(2027, 3, 29))),
    ],
)
def test_public_holidays_stay_free(services, start, holidays):
    """No appointments and bookings on holidays in Berlin (US-21)."""
    TestDataService(services.database, FakeClock(start)).generate(patients=50)
    appointments = scalars(services, select(Appointment))
    days = Counter(local(entry.starts_at).date() for entry in appointments)
    assert all(days[day] == 0 for day in holidays)
    assert days[holidays[0] - timedelta(1)] > 0
    free = public_holidays(start.year - 1) | public_holidays(start.year)
    booked = {local(entry.created_at).date() for entry in appointments}
    assert not booked & free
    assert all(day.weekday() < 5 for day in booked)


def test_only_the_first_start_creates_test_data(tmp_path):
    """A restart keeps the data instead of adding new ones (AK 5)."""
    settings = Settings(
        data_dir=tmp_path / "daten",
        open_browser=False,
        test_data=True,
        test_patients=50,
    )
    for _ in range(2):
        app = create_app(settings, clock=FakeClock())
        database = app.extensions[EXTENSION_KEY].database
        with database.unit_of_work() as uow:
            count = uow.session.scalar(select(func.count(Patient.id)))
        database.dispose()
        assert count == 50


def test_contact_data_are_fictitious(generated, services):
    """Example domain, telephone numbers for media productions."""
    patients = scalars(services, select(Patient))
    emails = [patient.email for patient in patients if patient.email]
    phones = [patient.phone for patient in patients if patient.phone]
    assert emails and all(email.endswith("@example.org") for email in emails)
    assert all(re.fullmatch(r"[a-z.0-9]+@example\.org", e) for e in emails)
    assert phones and all(p.startswith("030 23125 ") for p in phones)
    numbers = [patient.insurance_number for patient in patients]
    assert len(set(numbers)) == len(numbers)
    for patient in patients:
        assert is_valid_insurance_number(
            patient.insurance_number, patient.insurance_type
        )


def test_same_day_gives_the_same_data(services, clock, tmp_path):
    """A fixed seed makes the data reproducible."""
    TestDataService(services.database, clock).generate(patients=50)
    other = create_app(
        Settings(data_dir=tmp_path / "zweite", open_browser=False),
        clock=FakeClock(),
    ).extensions[EXTENSION_KEY]
    TestDataService(other.database, FakeClock()).generate(patients=50)
    query = select(Patient.last_name, Patient.birth_date).order_by(Patient.id)
    first, second = scalars(services, query), scalars(other, query)
    other.database.dispose()
    assert first == second


def test_entries_have_a_change_history(generated, services, web):
    """Every generated entry appears in the change history (GR-07)."""
    diagnoses = scalars(services, select(Diagnosis.id))
    recorded = scalars(
        services,
        select(ChangeRecord.entity_id).where(
            ChangeRecord.entity_type == "diagnosis"
        ),
    )
    assert sorted(recorded) == sorted(diagnoses)
    web.login("sabine.keller")
    patient = scalars(services, select(Diagnosis.patient_id))[0]
    history = web.client.get(f"/patienten/{patient}/historie")
    assert history.status_code == 200
    assert "Dr. " in history.get_data(as_text=True)


def test_pages_work_with_the_test_data(generated, services, web):
    """Start page, overview of due measures, calendar and records."""
    web.login("laura.weber")
    for url in (
        "/",
        "/patienten/",
        "/faelligkeiten",
        "/faelligkeiten?filter=eingeplant",
        "/faelligkeiten?filter=abgelehnt",
        "/kalender?ansicht=woche",
        "/kalender?ansicht=tag&arzt=alle",
    ):
        response = web.client.get(url)
        assert response.status_code == 200, url
    day = web.client.get("/kalender?ansicht=tag&arzt=alle")
    assert "Dr. Miriam Lang" in day.get_data(as_text=True)
    patient = scalars(services, select(Patient.id))[0]
    for register in (
        "",
        "/diagnosen",
        "/anamnese",
        "/impfungen",
        "/vorsorge",
        "/termine",
    ):
        response = web.client.get(f"/patienten/{patient}{register}")
        assert response.status_code == 200, register


def test_some_persons_refused_a_measure(generated, services, clock):
    """Refusals of different measures; one follow-up has come (GR-35)."""
    refusals = scalars(services, select(MeasureRefusal))
    today = clock().date()
    active = [entry for entry in refusals if entry.follow_up_on > today]
    assert len(active) >= 2
    assert len({entry.measure_code for entry in active}) >= 2
    assert any(entry.follow_up_on <= today for entry in refusals)
    declined = scalars(
        services,
        select(RecallHint).where(RecallHint.status == HintStatus.DECLINED),
    )
    assert {hint.refusal_id for hint in declined} == {
        entry.id for entry in active
    }
    with services.database.unit_of_work() as uow:
        changes = uow.session.scalars(
            select(ChangeRecord).where(ChangeRecord.entity_type == "refusal")
        ).all()
    assert len(changes) == len(refusals)


def test_adults_smoke_drink_or_never_did(generated, services, clock):
    """Courses of smoking and alcohol follow GR-38 (US-24)."""
    today = clock().date()
    births = {
        person.id: person.birth_date
        for person in scalars(services, select(Patient))
    }
    entries = scalars(services, select(RiskFactor))
    by_person = defaultdict(list)
    for entry in entries:
        by_person[(entry.patient_id, entry.kind)].append(entry)
        if entry.since is not None:
            assert since_start(entry.since) <= today
            assert since_last_day(entry.since) >= births[entry.patient_id]
    states = Counter()
    for (patient_id, kind), found in by_person.items():
        assert age_on(births[patient_id], today) >= 18
        starts = [entry.since for entry in found]
        assert len(starts) == len(set(starts))
        periods = course((e.id, e.amount, e.since, e.version) for e in found)
        states[(kind, status_text(kind, periods).split(" ")[0])] += 1
    smoking = {
        word: count
        for (kind, word), count in states.items()
        if kind is RiskKind.SMOKING
    }
    assert smoking["nie"] >= 5
    assert smoking["rauchfrei"] >= 3
    assert sum(count for word, count in smoking.items() if word.isdigit()) >= 3
    assert states[(RiskKind.ALCOHOL, "trinkt")] >= 2
    changes = scalars(
        services,
        select(ChangeRecord.entity_id).where(
            ChangeRecord.entity_type == "risk_factor"
        ),
    )
    assert sorted(changes) == sorted(entry.id for entry in entries)
    authors = scalars(
        services,
        select(UserAccount.role)
        .join(ChangeRecord, ChangeRecord.user_id == UserAccount.id)
        .where(ChangeRecord.entity_type == "risk_factor"),
    )
    assert set(authors) == {Role.DOCTOR, Role.MEDICAL_ASSISTANT}


def test_family_history_is_partly_recorded(generated, services, clock):
    """Diseases, "keine bekannt" and gaps follow GR-40 (US-25)."""
    today = clock().date()
    entries = scalars(services, select(FamilyHistoryEntry))
    by_person = defaultdict(list)
    for entry in entries:
        by_person[entry.patient_id].append(entry)
        assert entry.lifted_on is None
        assert entry.recorded_on <= today
        if entry.condition is FamilyCondition.NONE_KNOWN:
            assert entry.relative is None
        else:
            assert entry.relative is not None
        if entry.condition is FamilyCondition.OTHER:
            assert entry.designation
        if entry.onset_age is not None:
            assert 0 <= entry.onset_age <= 120
    patients = len(scalars(services, select(Patient.id)))
    none_known = [
        found
        for found in by_person.values()
        if found[0].condition is FamilyCondition.NONE_KNOWN
    ]
    assert all(len(found) == 1 for found in none_known)
    assert len(none_known) >= 3
    assert len(by_person) - len(none_known) >= 10
    assert patients - len(by_person) >= 10
    for found in by_person.values():
        single = [
            (entry.relative, entry.condition, entry.designation)
            for entry in found
            if entry.relative is not None and entry.relative.single
        ]
        assert len(single) == len(set(single))
        assert len({entry.recorded_on for entry in found}) == 1
    risk_days = {
        entry.patient_id: change.changed_at
        for entry, change in _changes(services, RiskFactor, "risk_factor")
    }
    family_days = {
        entry.patient_id: change.changed_at
        for entry, change in _changes(
            services, FamilyHistoryEntry, "family_history"
        )
    }
    shared = set(risk_days) & set(family_days)
    assert shared
    assert all(risk_days[key] == family_days[key] for key in shared)
    authors = scalars(
        services,
        select(UserAccount.role)
        .join(ChangeRecord, ChangeRecord.user_id == UserAccount.id)
        .where(ChangeRecord.entity_type == "family_history"),
    )
    assert len(authors) == len(entries)
    assert set(authors) == {Role.DOCTOR, Role.MEDICAL_ASSISTANT}


def _changes(services, model, entity):
    """Return each entry of a model with its change record."""
    with services.database.unit_of_work() as uow:
        return list(
            uow.session.execute(
                select(model, ChangeRecord).join(
                    ChangeRecord,
                    (ChangeRecord.entity_id == model.id)
                    & (ChangeRecord.entity_type == entity),
                )
            ).all()
        )
