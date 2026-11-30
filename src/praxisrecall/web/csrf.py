"""
Protection against cross-site request forgery (NFA-06, AE-10).

Synchronizer token pattern: every session holds a random token that
each form sends as a hidden field. Changing requests without the
matching token are rejected before any view runs.
"""

import hmac
import secrets

from flask import Flask, request, session
from werkzeug.exceptions import BadRequest

SESSION_KEY = "csrf_token"
FORM_FIELD = "csrf_token"
HEADER = "X-CSRF-Token"
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class CsrfError(BadRequest):
    """A changing request arrived without a valid token."""

    german_message = (
        "Die Anfrage konnte nicht bestätigt werden. Bitte die Seite neu "
        "laden und erneut senden."
    )


def csrf_token() -> str:
    """
    Return the token of the current session and create it if needed.

    input arguments:
    - none
    dependencies:
    - flask.session
    output arguments:
    Token for the hidden form field (str)
    """
    token = session.get(SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[SESSION_KEY] = token
    return token


def renew_csrf_token() -> None:
    """
    Replace the token, e.g. after a login.

    input arguments:
    - none
    dependencies:
    - flask.session
    output arguments:
    none
    """
    session[SESSION_KEY] = secrets.token_urlsafe(32)


def check_csrf() -> None:
    """
    Reject changing requests without the token of the session.

    input arguments:
    - none
    dependencies:
    - flask.request, flask.session
    output arguments:
    none; raises CsrfError (HTTP 400)
    """
    if request.method in _SAFE_METHODS:
        return
    expected = session.get(SESSION_KEY)
    sent = request.form.get(FORM_FIELD) or request.headers.get(HEADER, "")
    if not expected or not sent or not hmac.compare_digest(expected, sent):
        raise CsrfError()


def register_csrf(app: Flask) -> None:
    """
    Register the token check and the template function csrf_token.

    input arguments:
    - app: Flask application
    dependencies:
    - check_csrf, csrf_token
    output arguments:
    none
    """
    app.before_request(check_csrf)
    app.add_template_global(csrf_token, "csrf_token")
