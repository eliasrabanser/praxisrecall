"""
Error pages of PraxisRecall in German (NFA-12).

Each page says what happened and how to continue. Technical details of
unexpected errors appear only in the log file.
"""

import logging

from flask import Flask, g, render_template
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)

_DEFAULT_ERROR = (
    "Fehler",
    "Die Anfrage konnte nicht verarbeitet werden. Bitte zur Startseite "
    "zurückkehren und es erneut versuchen.",
)
_ERRORS = {
    400: (
        "Ungültige Anfrage",
        "Die Anfrage konnte nicht verarbeitet werden. Bitte die "
        "Eingaben prüfen und erneut senden.",
    ),
    403: (
        "Kein Zugriff",
        "Für diesen Bereich fehlt die Berechtigung. Bei Bedarf hilft "
        "die Administration der Praxis weiter.",
    ),
    404: (
        "Seite nicht gefunden",
        "Diese Adresse gibt es in PraxisRecall nicht. Über die "
        "Navigation geht es zurück zur Startseite.",
    ),
    405: (
        "Aktion nicht möglich",
        "Diese Aktion ist an dieser Stelle nicht vorgesehen.",
    ),
    413: (
        "Daten zu groß",
        "Die gesendeten Daten überschreiten die zulässige Größe.",
    ),
    500: (
        "Interner Fehler",
        "Die Aktion konnte nicht abgeschlossen werden. Die Details "
        "stehen in der Protokolldatei im Datenverzeichnis.",
    ),
}


def handle_http_error(error: HTTPException) -> tuple[str, int]:
    """
    Render the German error page of an HTTP error.

    input arguments:
    - error: HTTP error raised during the request
    dependencies:
    - template error.html; marks server errors in g.server_error, so
      that the navigation reads nothing from the database (Ä-33)
    output arguments:
    Tuple of the rendered page and the HTTP status code
    """
    code = error.code or 500
    if code >= 500:
        original = getattr(error, "original_exception", None)
        logger.error("Interner Fehler", exc_info=original or error)
        # The cause may be the database: the page must not need it.
        g.server_error = True
    title, message = _ERRORS.get(code, _DEFAULT_ERROR)
    message = getattr(error, "german_message", None) or message
    page = render_template(
        "error.html", code=code, title=title, message=message
    )
    return page, code


def register_error_handlers(app: Flask) -> None:
    """
    Register the error pages of the application.

    input arguments:
    - app: Flask application
    dependencies:
    - handle_http_error
    output arguments:
    none
    """
    app.register_error_handler(HTTPException, handle_http_error)
