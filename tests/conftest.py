"""Shared fixtures of the PraxisRecall test suite."""

from datetime import datetime, timedelta

import pytest

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.services.account_service import TEST_PASSWORD
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY

#: Start time of the controllable clock (UTC).
START = datetime(2026, 12, 1, 8, 0)


class FakeClock:
    """
    Controllable clock for tests (UTC without time zone).

    attributes:
    - now: current point in time of the clock
    """

    def __init__(self, start: datetime = START) -> None:
        """Start the clock at the given point in time."""
        self.now = start

    def __call__(self) -> datetime:
        """Return the current point in time."""
        return self.now

    def advance(self, **delta: float) -> None:
        """Move the clock forward by a time span such as 15 minutes."""
        self.now += timedelta(**delta)


class WebSession:
    """
    Browser-like helper that sends forms with a valid CSRF token.

    attributes:
    - client: Flask test client
    """

    def __init__(self, client) -> None:
        """Wrap a Flask test client."""
        self.client = client

    def token(self) -> str:
        """Return the CSRF token of the session, loading it if needed."""
        with self.client.session_transaction() as session:
            token = session.get("csrf_token")
        if token is None:
            self.client.get("/anmelden")
            with self.client.session_transaction() as session:
                token = session.get("csrf_token")
        return token

    def post(self, url: str, data: dict | None = None):
        """Send a form; a csrf_token in data replaces the valid one."""
        form = {"csrf_token": self.token(), **(data or {})}
        return self.client.post(url, data=form)

    def login(
        self, username: str = "sabine.keller", password: str = TEST_PASSWORD
    ):
        """Log in with a test account (default: Dr. Sabine Keller)."""
        return self.post(
            "/anmelden", {"username": username, "password": password}
        )


@pytest.fixture
def settings(tmp_path):
    """Provide settings with an empty temporary data directory."""
    return Settings(data_dir=tmp_path / "daten", open_browser=False)


@pytest.fixture
def clock():
    """Provide a controllable clock."""
    return FakeClock()


@pytest.fixture
def app(settings, clock):
    """Provide a PraxisRecall application with a new database."""
    application = create_app(settings, clock=clock)
    application.config["TESTING"] = True
    yield application
    application.extensions[EXTENSION_KEY].database.dispose()


@pytest.fixture
def services(app):
    """Provide the services of the application."""
    return app.extensions[EXTENSION_KEY]


@pytest.fixture
def client(app):
    """Provide a test client of the application."""
    return app.test_client()


@pytest.fixture
def web(client):
    """Provide a test client that handles CSRF tokens and logins."""
    return WebSession(client)


@pytest.fixture
def database(tmp_path):
    """Provide an empty database in a temporary directory."""
    db = Database(tmp_path / "test.db")
    yield db
    db.dispose()
