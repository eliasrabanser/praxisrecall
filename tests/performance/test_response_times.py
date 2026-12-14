"""
Measurement of the response times with 1,000 persons (NFA-15).

Pages are built in at most two seconds; the overview of due measures,
whose recall check covers all records, in at most five seconds. The
test data of US-21 provide the data set. Every page is requested three
times and the median counts, so that a single delay of the test machine
does not decide. The environment variable PRAXISRECALL_LOAD_PATIENTS
changes the number of persons, e.g. to 5,000 for a further measurement.
With "pytest -s" the measurements are printed as a table.
"""

import os
import statistics
import time

import pytest
from sqlalchemy import func, select

from praxisrecall.config import Settings
from praxisrecall.persistence.models import PerformedMeasure
from praxisrecall.services.testdata_service import TestDataService
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY
from tests.conftest import FakeClock, WebSession

#: Persons of the measured data set (NFA-15: 1,000).
PATIENTS = int(os.environ.get("PRAXISRECALL_LOAD_PATIENTS", "1000"))
#: Requests per page; the median of them counts.
REPEAT = 3
#: Limits of NFA-15 in seconds.
PAGE_LIMIT, DUE_LIST_LIMIT = 2.0, 5.0


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    """Create an application with the test data of PATIENTS persons."""
    clock = FakeClock()
    data_dir = tmp_path_factory.mktemp("messung") / "daten"
    app = create_app(Settings(data_dir=data_dir, open_browser=False), clock)
    app.config["TESTING"] = True
    services = app.extensions[EXTENSION_KEY]
    started = time.perf_counter()
    summary = TestDataService(services.database, clock).generate(PATIENTS)
    yield app, services, summary, time.perf_counter() - started
    services.database.dispose()


def measure(request) -> tuple[float, float]:
    """
    Request a page several times and return median and maximum.

    input arguments:
    - request: function that sends the request and returns the response
    dependencies:
    - REPEAT
    output arguments:
    Median and maximum of the durations in seconds
    """
    durations = []
    for _ in range(REPEAT):
        started = time.perf_counter()
        response = request()
        durations.append(time.perf_counter() - started)
        assert response.status_code == 200
    return statistics.median(durations), max(durations)


def busiest_patient(services) -> int:
    """Return the person with the most vaccinations and examinations."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(
            select(PerformedMeasure.patient_id)
            .group_by(PerformedMeasure.patient_id)
            .order_by(func.count().desc(), PerformedMeasure.patient_id)
            .limit(1)
        )


def test_pages_are_built_within_the_limits(loaded):
    """Every page within two seconds, D09 within five (NFA-15)."""
    app, services, summary, generation = loaded
    patient = busiest_patient(services)
    record = f"/patienten/{patient}"
    doctor = WebSession(app.test_client())
    doctor.login("sabine.keller")
    admin = WebSession(app.test_client())
    admin.login("thomas.brandt")
    pages = [
        ("Startseite", doctor, "/", PAGE_LIMIT),
        ("Patientenliste", doctor, "/patienten/", PAGE_LIMIT),
        (
            "Patientenliste, Seite 10",
            doctor,
            "/patienten/?seite=10",
            PAGE_LIMIT,
        ),
        ("Suche nach Name", doctor, "/patienten/?q=Müller", PAGE_LIMIT),
        ("Akte: Übersicht", doctor, record, PAGE_LIMIT),
        ("Akte: Diagnosen", doctor, f"{record}/diagnosen", PAGE_LIMIT),
        ("Akte: Medikation", doctor, f"{record}/medikation", PAGE_LIMIT),
        ("Akte: Vitalwerte", doctor, f"{record}/vitalwerte", PAGE_LIMIT),
        ("Akte: Anamnese", doctor, f"{record}/anamnese", PAGE_LIMIT),
        ("Akte: Impfungen", doctor, f"{record}/impfungen", PAGE_LIMIT),
        ("Akte: Vorsorge", doctor, f"{record}/vorsorge", PAGE_LIMIT),
        ("Akte: Termine", doctor, f"{record}/termine", PAGE_LIMIT),
        ("Akte: Allergien", doctor, f"{record}/allergien", PAGE_LIMIT),
        ("Akte: Stammdaten", doctor, f"{record}/stammdaten", PAGE_LIMIT),
        (
            "Akte: Änderungshistorie",
            doctor,
            f"{record}/historie",
            PAGE_LIMIT,
        ),
        ("Kalender: Woche", doctor, "/kalender?ansicht=woche", PAGE_LIMIT),
        (
            "Kalender: Tag, alle Ärzt:innen",
            doctor,
            "/kalender?ansicht=tag&arzt=alle",
            PAGE_LIMIT,
        ),
        ("Fälligkeiten", doctor, "/faelligkeiten", DUE_LIST_LIMIT),
        (
            "Fälligkeiten: überfällig",
            doctor,
            "/faelligkeiten?filter=ueberfaellig",
            DUE_LIST_LIMIT,
        ),
        ("Benutzerverwaltung", admin, "/verwaltung/benutzer", PAGE_LIMIT),
        (
            "Zugriffsprotokoll",
            admin,
            "/verwaltung/zugriffsprotokoll",
            PAGE_LIMIT,
        ),
        ("Recall-Regeln", admin, "/verwaltung/regeln", PAGE_LIMIT),
        ("Datensicherung", admin, "/verwaltung/datensicherung", PAGE_LIMIT),
        (
            "Recall-Regel mit Vorschau",
            admin,
            "/verwaltung/regeln/3",
            PAGE_LIMIT,
        ),
    ]
    results = [
        (name, *measure(lambda s=session, u=url: s.client.get(u)), limit)
        for name, session, url, limit in pages
    ]
    export = measure(lambda: doctor.post(f"{record}/export"))
    results.append(("Export der Akte", *export, PAGE_LIMIT))
    print(
        f"\nNFA-15: {summary.patients} Personen, {summary.entries} "
        f"Einträge, {summary.appointments} Termine; Testdaten in "
        f"{generation:.1f} s erzeugt"
    )
    print(f"{'Seite':<34}{'Median':>10}{'Maximum':>10}{'Grenze':>9}")
    for name, median, worst, limit in results:
        print(
            f"{name:<34}{median * 1000:>7.0f} ms{worst * 1000:>7.0f} ms"
            f"{limit:>7.0f} s"
        )
    slow = [name for name, median, _, limit in results if median > limit]
    assert slow == []
