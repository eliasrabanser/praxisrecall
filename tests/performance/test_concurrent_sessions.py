"""
Measurement with several sessions working at the same time (NFA-25).

A real server, Waitress with the threads of the launcher, serves the
test data of PRAXISRECALL_LOAD_PATIENTS persons (default 10,000).
PRAXISRECALL_LOAD_SESSIONS sessions log in over HTTP and work at the
same time: doctors open records and their registers, medical assistants
look at the due measures and the calendar, search persons and record
vital signs, the administration reads the access log. Every session
repeats its round PRAXISRECALL_LOAD_ROUNDS times (default 5) and pauses
between two clicks like a person reading the page, on average
PRAXISRECALL_LOAD_THINK seconds (default 3; 1 triples the clicks, 0
gives a stress test). Per page the 95th percentile must keep the limits
of NFA-15.

The test only runs if PRAXISRECALL_LOAD_SESSIONS is set, because the
data set takes a while to build. With "pytest -s" the measurements are
printed as a table.
"""

import http.cookiejar
import math
import os
import random
import re
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

import pytest
from sqlalchemy import select
from waitress import create_server

from praxisrecall.config import Settings
from praxisrecall.launcher import SERVER_THREADS
from praxisrecall.persistence.models import Patient
from praxisrecall.services.account_service import TEST_PASSWORD
from praxisrecall.services.testdata_service import TestDataService
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY
from tests.conftest import FakeClock

#: Sessions working at the same time (NFA-25: 10); 0 skips the test.
SESSIONS = int(os.environ.get("PRAXISRECALL_LOAD_SESSIONS", "0"))
#: Persons of the data set (NFA-25: 10,000).
PATIENTS = int(os.environ.get("PRAXISRECALL_LOAD_PATIENTS", "10000"))
#: Rounds of every session.
ROUNDS = int(os.environ.get("PRAXISRECALL_LOAD_ROUNDS", "5"))
#: Average pause between two clicks in seconds (NFA-25: 3).
THINK = float(os.environ.get("PRAXISRECALL_LOAD_THINK", "3"))
#: Limits of NFA-15 in seconds.
PAGE_LIMIT, DUE_LIST_LIMIT = 2.0, 5.0
#: Accounts of the sessions in turn: with ten sessions four for the
#: doctors, five for the medical assistants and one for the
#: administration, as at the workstations of the personas.
ACCOUNTS = (
    "sabine.keller",
    "laura.weber",
    "miriam.lang",
    "jana.roth",
    "selin.arslan",
    "sabine.keller",
    "laura.weber",
    "miriam.lang",
    "jana.roth",
    "thomas.brandt",
)
DOCTORS = {"sabine.keller", "miriam.lang"}
ADMINISTRATION = {"thomas.brandt"}
TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')

pytestmark = pytest.mark.skipif(
    SESSIONS < 1, reason="PRAXISRECALL_LOAD_SESSIONS ist nicht gesetzt"
)


def field_value(page: str, name: str) -> str:
    """Return the value of a text field of a form page."""
    found = re.search(rf'name="{name}" type="[^"]*" value="([^"]*)"', page)
    return found.group(1) if found else ""


class Workstation:
    """
    Browser of one workstation: an HTTP session with its own cookies.

    attributes:
    - base: address of the server
    - opener: URL opener with the cookie jar of the session
    - log: list receiving (page, seconds, success) of every request
    """

    def __init__(self, base: str, log: list) -> None:
        """Open a session without cookies."""
        self.base = base
        self.log = log
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def open(self, page: str, path: str, form: dict | None = None) -> str:
        """
        Request a page like a browser, following redirects.

        input arguments:
        - page: name of the page in the table
        - path: path of the page on the server
        - form: form fields to send, or None for a GET request
        dependencies:
        - opener
        output arguments:
        The HTML of the page (str); the duration lands in the log
        """
        data = None if form is None else urllib.parse.urlencode(form).encode()
        started = time.perf_counter()
        try:
            with self.opener.open(self.base + path, data, 60) as response:
                body = response.read().decode("utf-8")
                status = response.status
        except urllib.error.HTTPError as failure:
            body, status = "", failure.code
        self.log.append((page, time.perf_counter() - started, status == 200))
        return body

    def login(self, username: str) -> bool:
        """Log in with a test account; True if the start page follows."""
        token = TOKEN.search(self.open("Anmeldung", "/anmelden")).group(1)
        start = self.open(
            "Anmeldung",
            "/anmelden",
            {
                "csrf_token": token,
                "username": username,
                "password": TEST_PASSWORD,
            },
        )
        return "Abmelden" in start

    def record_vitals(self, patient: int) -> bool:
        """Record weight and blood pressure; True if they were saved."""
        address = f"/patienten/{patient}/vitalwerte/neu"
        form = self.open("Vitalwerte: Formular", address)
        saved = self.open(
            "Vitalwerte: Speichern",
            address,
            {
                "csrf_token": TOKEN.search(form).group(1),
                "measured_on": field_value(form, "measured_on"),
                "measured_time": field_value(form, "measured_time"),
                "height_cm": "",
                "weight_kg": "72,5",
                "systolic": "128",
                "diastolic": "82",
            },
        )
        return "Die Vitalwerte wurden gespeichert." in saved


def pause(rng: random.Random) -> None:
    """Wait like a person reading the page."""
    if THINK > 0:
        time.sleep(rng.uniform(0.5, 1.5) * THINK)


def work_round(station, username, rng, patients, names) -> bool:
    """
    Do one round of a role: the pages its staff typically opens.

    input arguments:
    - station: workstation of the session
    - username: account of the session
    - rng: random generator of the session
    - patients: primary keys of all persons
    - names: last names to search for
    dependencies:
    - Workstation, pause
    output arguments:
    True if the vital signs of the round were saved
    """
    record = f"/patienten/{rng.choice(patients)}"
    search = "/patienten/?" + urllib.parse.urlencode({"q": rng.choice(names)})
    if username in ADMINISTRATION:
        pages = [
            ("Zugriffsprotokoll", "/verwaltung/zugriffsprotokoll"),
            ("Benutzerverwaltung", "/verwaltung/benutzer"),
            ("Recall-Regeln", "/verwaltung/regeln"),
        ]
    elif username in DOCTORS:
        pages = [
            ("Startseite", "/"),
            ("Suche nach Name", search),
            ("Akte: Übersicht", record),
            ("Akte: Diagnosen", f"{record}/diagnosen"),
            ("Akte: Medikation", f"{record}/medikation"),
            ("Akte: Anamnese", f"{record}/anamnese"),
            ("Akte: Änderungshistorie", f"{record}/historie"),
        ]
    else:
        pages = [
            ("Startseite", "/"),
            ("Fälligkeiten", "/faelligkeiten"),
            ("Suche nach Name", search),
            ("Akte: Übersicht", record),
            ("Kalender: Woche", "/kalender?ansicht=woche"),
        ]
    for page, path in pages:
        station.open(page, path)
        pause(rng)
    if username in ADMINISTRATION:
        return True
    saved = station.record_vitals(int(record.rsplit("/", 1)[1]))
    pause(rng)
    return saved


def percentile(durations: list[float], share: float) -> float:
    """Return the value below which the given share of durations lie."""
    ordered = sorted(durations)
    return ordered[max(math.ceil(share * len(ordered)) - 1, 0)]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """Serve the test data of PATIENTS persons with Waitress."""
    clock = FakeClock()
    data_dir = tmp_path_factory.mktemp("last") / "daten"
    app = create_app(Settings(data_dir=data_dir, open_browser=False), clock)
    services = app.extensions[EXTENSION_KEY]
    summary = TestDataService(services.database, clock).generate(PATIENTS)
    with services.database.unit_of_work() as uow:
        patients = list(uow.session.scalars(select(Patient.id)))
        names = sorted(set(uow.session.scalars(select(Patient.last_name))))
    serving = create_server(
        app, host="127.0.0.1", port=0, threads=SERVER_THREADS
    )
    thread = threading.Thread(target=serving.run, daemon=True)
    thread.start()
    yield (
        f"http://127.0.0.1:{serving.effective_port}",
        summary,
        patients,
        names,
    )
    serving.close()
    services.database.dispose()


def test_sessions_work_at_the_same_time(server):
    """All sessions keep the limits of NFA-15 at the same time (NFA-25)."""
    base, summary, patients, names = server
    log, failures, saved = [], [], []
    ready = threading.Barrier(SESSIONS)

    def session(number: int) -> None:
        username = ACCOUNTS[number % len(ACCOUNTS)]
        rng = random.Random(number)  # noqa: S311
        station = Workstation(base, log)
        try:
            assert station.login(username), f"{username} nicht angemeldet"
            ready.wait(timeout=120)
            for _ in range(ROUNDS):
                saved.append(
                    work_round(station, username, rng, patients, names)
                )
        except Exception as failure:  # noqa: BLE001 - reported below
            failures.append(f"Sitzung {number + 1}: {failure!r}")

    threads = [
        threading.Thread(target=session, args=(number,))
        for number in range(SESSIONS)
    ]
    started = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed = time.perf_counter() - started
    by_page = defaultdict(list)
    for page, seconds, success in log:
        by_page[page].append(seconds)
        if not success:
            failures.append(f"{page}: Fehler")
    print(
        f"\nNFA-25: {summary.patients} Personen, {SESSIONS} Sitzungen, "
        f"{ROUNDS} Runden, Denkpause {THINK:g} s; {len(log)} Anfragen in "
        f"{elapsed:.0f} s, {SERVER_THREADS} Server-Threads"
    )
    print(
        f"{'Seite':<26}{'Anzahl':>7}{'Median':>10}{'95 %':>10}"
        f"{'Maximum':>10}{'Grenze':>8}"
    )
    slow = []
    for page in sorted(by_page):
        durations = by_page[page]
        limit = DUE_LIST_LIMIT if page == "Fälligkeiten" else PAGE_LIMIT
        median = statistics.median(durations)
        high = percentile(durations, 0.95)
        print(
            f"{page:<26}{len(durations):>7}{median * 1000:>7.0f} ms"
            f"{high * 1000:>7.0f} ms{max(durations) * 1000:>7.0f} ms"
            f"{limit:>6.0f} s"
        )
        if high > limit:
            slow.append(page)
    assert failures == []
    assert all(saved)
    assert slow == []
