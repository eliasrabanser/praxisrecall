"""Shared fixtures of the PraxisRecall test suite."""

import pytest

from praxisrecall.config import Settings
from praxisrecall.persistence.database import Database
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY


@pytest.fixture
def settings(tmp_path):
    """Provide settings with an empty temporary data directory."""
    return Settings(data_dir=tmp_path / "daten", open_browser=False)


@pytest.fixture
def app(settings):
    """Provide a PraxisRecall application with a new database."""
    application = create_app(settings)
    application.config["TESTING"] = True
    yield application
    application.extensions[EXTENSION_KEY].database.dispose()


@pytest.fixture
def client(app):
    """Provide a test client of the application."""
    return app.test_client()


@pytest.fixture
def database(tmp_path):
    """Provide an empty database in a temporary directory."""
    db = Database(tmp_path / "test.db")
    yield db
    db.dispose()
