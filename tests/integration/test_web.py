"""Tests of the web layer: status page, health check, security."""

import re

from flask import url_for

from praxisrecall.config import program_dir
from praxisrecall.web import create_app
from praxisrecall.web.context import EXTENSION_KEY
from praxisrecall.web.security import STATIC_CACHE_CONTROL


def test_system_status_shows_data_location_in_german(web):
    """The status page answers in German and shows the data location."""
    web.login("thomas.brandt")
    response = web.client.get("/system")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<html lang="de">' in page
    assert "praxisrecall.db" in page


def test_health_check_identifies_praxisrecall(client):
    """The health check names application and version (AE-07)."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["app"] == "PraxisRecall"


def test_security_headers_are_set(client):
    """Every page carries the security headers (NFA-06)."""
    headers = client.get("/anmelden").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"


def test_static_files_may_be_cached(client):
    """Style sheets and fonts stay in the browser cache (Ä-30, AE-34)."""
    for path in (
        "/static/css/app.css",
        "/static/fonts/IBMPlexSans-Regular.woff2",
    ):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == STATIC_CACHE_CONTROL
        response.close()


def test_missing_static_file_is_not_kept(client):
    """Only existing files are cached; a 404 is asked for again."""
    response = client.get("/static/css/fehlt.css")
    assert response.status_code == 404
    assert "max-age" not in response.headers.get("Cache-Control", "")


def test_static_urls_carry_a_fingerprint(client, app):
    """A changed file gets a new URL, so updates reach every browser."""
    page = client.get("/anmelden").get_data(as_text=True)
    found = re.search(r'href="/static/css/app\.css\?v=([0-9a-f]{10})"', page)
    assert found is not None
    with app.test_request_context():
        assert url_for("static", filename="css/app.css").endswith(found[1])
        assert url_for("static", filename="fehlt.css") == "/static/fehlt.css"


def test_unknown_address_shows_german_error_page(client):
    """Unknown addresses lead to a German error page (NFA-12)."""
    response = client.get("/gibt-es-nicht")
    assert response.status_code == 404
    assert "Seite nicht gefunden" in response.get_data(as_text=True)


def test_session_cookie_is_protected(app):
    """Session cookies are hidden from scripts and other sites."""
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Strict"


def test_database_lies_in_data_dir_outside_program_folder(app, settings):
    """The database file lies in the data directory (NFA-24)."""
    status = app.extensions[EXTENSION_KEY].system.status()
    assert status.database_path.parent == settings.data_dir
    assert status.database_path.exists()
    assert not status.database_path.is_relative_to(program_dir())


def test_data_survive_restarts(settings):
    """Data remain after the application is started again (NFA-24)."""
    for _ in range(3):
        application = create_app(settings)
        services = application.extensions[EXTENSION_KEY]
        status = services.system.status()
        services.database.dispose()
    assert status.start_count == 3
    assert status.first_start_at <= status.last_start_at
