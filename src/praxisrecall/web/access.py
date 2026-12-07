"""
Sessions and access control of the web layer (NFA-02, NFA-05, AE-12).

Every view declares who may call it: everybody (public), every
logged-in person (login_required) or persons whose role has a certain
permission (requires). A view without declaration cannot be called at
all, so a forgotten check never opens an area (secure by default).

A session belongs to the secret key it was started with. A restore of
a backup replaces the key and so ends all sessions (NFA-17, AE-33).
"""

import hashlib
import hmac
from collections.abc import Callable
from datetime import datetime

from flask import (
    Flask,
    abort,
    current_app,
    flash,
    g,
    redirect,
    request,
    session,
    url_for,
)

from praxisrecall.config import renew_secret_key
from praxisrecall.domain.accounts import session_expired
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.permissions import Permission, has_permission
from praxisrecall.web.context import services

PUBLIC = "public"
LOGIN = "login"
USER_KEY = "user_id"
ACTIVITY_KEY = "last_activity"
#: Identifies the secret key a session was started with.
KEY_ID_KEY = "key_id"
_KEY_ID_LABEL = b"praxisrecall-sitzung"
MSG_SESSION_RESTORED = (
    "Die Administration hat den Datenbestand aus einer Sicherung "
    "wiederhergestellt. Bitte erneut anmelden."
)
_ACCESS_ATTRIBUTE = "praxisrecall_access"
_PASSIVE_ATTRIBUTE = "praxisrecall_passive"
#: Endpoints usable while the initial password has to be changed.
_PASSWORD_CHANGE_ENDPOINTS = frozenset({"auth.change_password", "auth.logout"})


def public(view: Callable) -> Callable:
    """
    Declare a view as accessible without login.

    input arguments:
    - view: view function
    dependencies:
    - none
    output arguments:
    The same view function
    """
    setattr(view, _ACCESS_ATTRIBUTE, PUBLIC)
    return view


def login_required(view: Callable) -> Callable:
    """
    Declare a view as accessible for every logged-in person.

    input arguments:
    - view: view function
    dependencies:
    - none
    output arguments:
    The same view function
    """
    setattr(view, _ACCESS_ATTRIBUTE, LOGIN)
    return view


def requires(permission: Permission) -> Callable[[Callable], Callable]:
    """
    Declare the permission a view requires (NFA-02).

    input arguments:
    - permission: permission according to the permission matrix
    dependencies:
    - none
    output arguments:
    Decorator that marks the view function
    """

    def mark(view: Callable) -> Callable:
        """Store the required permission at the view function."""
        setattr(view, _ACCESS_ATTRIBUTE, permission)
        return view

    return mark


def passive(view: Callable) -> Callable:
    """
    Declare that calling a view does not count as activity (US-13).

    input arguments:
    - view: view function, e.g. the automatic calendar update
    dependencies:
    - none
    output arguments:
    The same view function
    """
    setattr(view, _PASSIVE_ATTRIBUTE, True)
    return view


def declared_access(view: Callable | None) -> str | Permission | None:
    """
    Return the access declaration of a view function.

    input arguments:
    - view: view function, or None
    dependencies:
    - none
    output arguments:
    PUBLIC, LOGIN, a Permission, or None if nothing is declared
    """
    return getattr(view, _ACCESS_ATTRIBUTE, None)


def _parse_time(value: str | None) -> datetime | None:
    """
    Read a point in time stored in the session.

    input arguments:
    - value: ISO formatted point in time, or None
    dependencies:
    - none
    output arguments:
    Point in time (datetime), or None if missing or invalid
    """
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def session_key_id() -> str:
    """
    Identify the current secret key for the session.

    The value is derived with HMAC, so it reveals nothing about the key.

    input arguments:
    - none
    dependencies:
    - flask.current_app (secret key)
    output arguments:
    Identifier of 16 hexadecimal digits (str)
    """
    key = current_app.secret_key.encode("ascii")
    digest = hmac.new(key, _KEY_ID_LABEL, hashlib.sha256)
    return digest.hexdigest()[:16]


def end_all_sessions() -> None:
    """
    End every session, the current one included (NFA-17, AE-33).

    A new secret key replaces the old one and is stored for restarts.
    The old key remains valid for reading cookies until the next start,
    so that ended sessions can be recognised and their persons informed.

    input arguments:
    - none
    dependencies:
    - renew_secret_key, Settings.secret_key_path
    output arguments:
    none
    """
    app = current_app
    previous = app.secret_key
    fallbacks = app.config.get("SECRET_KEY_FALLBACKS") or []
    app.config["SECRET_KEY_FALLBACKS"] = [*fallbacks, previous]
    app.config["SECRET_KEY"] = renew_secret_key(
        services().settings.secret_key_path
    )
    session.clear()


def _load_user() -> None:
    """
    Load the logged-in person and end inactive sessions (NFA-05).

    Sessions started before a restore are ended first, before their
    account is looked up in the restored data (NFA-17).

    input arguments:
    - none
    dependencies:
    - AccountService, AuditService, session_expired, session_key_id
    output arguments:
    none; sets g.user to the person or None
    """
    g.user = None
    user_id = session.get(USER_KEY)
    if user_id is None:
        return
    if session.get(KEY_ID_KEY) != session_key_id():
        # Sessions of an earlier version have no key identifier.
        restored = KEY_ID_KEY in session
        session.clear()
        if restored:
            flash(MSG_SESSION_RESTORED, "info")
        return
    now = services().clock()
    last_activity = _parse_time(session.get(ACTIVITY_KEY))
    if last_activity is None or session_expired(last_activity, now):
        services().audit.record(user_id, AccessAction.SESSION_EXPIRED)
        session.clear()
        flash(
            "Die Sitzung wurde nach 15 Minuten ohne Aktivität beendet. "
            "Bitte erneut anmelden.",
            "info",
        )
        return
    g.user = services().accounts.session_user(user_id)
    if g.user is None:
        session.clear()
        return
    view = current_app.view_functions.get(request.endpoint)
    if not getattr(view, _PASSIVE_ATTRIBUTE, False):
        session[ACTIVITY_KEY] = now.isoformat()


def check_access():
    """
    Load the session and check the access to the requested view.

    input arguments:
    - none
    dependencies:
    - _load_user, declared_access, has_permission
    output arguments:
    None to continue, a redirect, or an HTTP error (403)
    """
    _load_user()
    endpoint = request.endpoint
    if endpoint is None:
        return None
    if endpoint == "static":
        return None
    access = declared_access(current_app.view_functions.get(endpoint))
    if access == PUBLIC:
        return None
    if g.user is None:
        return redirect(url_for("auth.login"))
    if (
        g.user.must_change_password
        and endpoint not in _PASSWORD_CHANGE_ENDPOINTS
    ):
        flash("Bitte zuerst ein eigenes Passwort festlegen.", "info")
        return redirect(url_for("auth.change_password"))
    if access == LOGIN:
        return None
    if isinstance(access, Permission) and has_permission(g.user.role, access):
        return None
    abort(403)


def register_access(app: Flask) -> None:
    """
    Register the session and access check for every request.

    input arguments:
    - app: Flask application
    dependencies:
    - check_access
    output arguments:
    none
    """
    app.before_request(check_access)


def can(permission: Permission) -> bool:
    """
    Check in templates whether the logged-in person has a permission.

    The check only hides controls; every view still declares and checks
    its own permission (AE-12).

    input arguments:
    - permission: permission of table 7
    dependencies:
    - has_permission
    output arguments:
    True if a person is logged in and has the permission
    """
    user = g.get("user")
    return user is not None and has_permission(user.role, permission)
