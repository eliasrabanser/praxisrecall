"""
Login, logout, password change and keyboard shortcuts (D01, D16).

After a login the session is cleared and refilled, so that an earlier
session cookie cannot be taken over (session fixation). Every person
can switch the keyboard shortcuts of the navigation off and on again
for the own account (Ä-05, AE-38).
"""

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.wrappers import Response

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import ValidationError
from praxisrecall.services.account_service import AuthenticationError
from praxisrecall.web.access import (
    ACTIVITY_KEY,
    KEY_ID_KEY,
    USER_KEY,
    login_required,
    public,
    session_key_id,
)
from praxisrecall.web.context import services
from praxisrecall.web.csrf import renew_csrf_token

bp = Blueprint("auth", __name__)


@bp.route("/anmelden", methods=["GET", "POST"])
@public
def login() -> str | Response:
    """
    Show the login dialog and log a person in (D01, US-01).

    input arguments:
    - none (form fields username and password)
    dependencies:
    - AccountService.authenticate, template login.html
    output arguments:
    The login page, or a redirect to the start page
    """
    if g.user is not None:
        return redirect(url_for("main.index"))
    error = None
    username = ""
    if request.method == "POST":
        username = request.form.get("username", "")
        try:
            user = services().accounts.authenticate(
                username, request.form.get("password", "")
            )
        except AuthenticationError as failure:
            error = failure.message
        else:
            session.clear()
            session[USER_KEY] = user.id
            session[KEY_ID_KEY] = session_key_id()
            session[ACTIVITY_KEY] = services().clock().isoformat()
            renew_csrf_token()
            return redirect(url_for("main.index"))
    return render_template("login.html", error=error, username=username)


@bp.post("/abmelden")
@login_required
def logout() -> Response:
    """
    Log the person out and end the session.

    input arguments:
    - none
    dependencies:
    - AuditService.record
    output arguments:
    Redirect to the login page
    """
    services().audit.record(g.user.id, AccessAction.LOGOUT)
    session.clear()
    flash("Die Abmeldung war erfolgreich.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/passwort", methods=["GET", "POST"])
@login_required
def change_password() -> str | Response:
    """
    Show the password dialog and change the password (US-17).

    input arguments:
    - none (form fields current_password, new_password,
      repeat_password)
    dependencies:
    - AccountService.change_password, template password.html
    output arguments:
    The password page, or a redirect to the start page
    """
    errors = {}
    if request.method == "POST":
        try:
            services().accounts.change_password(
                g.user.id,
                request.form.get("current_password", ""),
                request.form.get("new_password", ""),
                request.form.get("repeat_password", ""),
            )
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            flash("Das Passwort wurde geändert.", "info")
            return redirect(url_for("main.index"))
    return render_template(
        "password.html", errors=errors, forced=g.user.must_change_password
    )


#: Messages after switching the keyboard shortcuts (Ä-05).
SHORTCUTS_ON = "Die Tastenkürzel sind eingeschaltet."
SHORTCUTS_OFF = "Die Tastenkürzel sind ausgeschaltet."


@bp.route("/tastenkuerzel", methods=["GET", "POST"])
@login_required
def shortcuts() -> str | Response:
    """
    Show the keyboard shortcuts and switch them on or off (D16, Ä-05).

    WCAG 2.2, success criterion 2.1.4, requires that shortcuts of a
    single character key can be switched off (AE-38).

    input arguments:
    - none (form field enabled: "1" switches on, "0" switches off)
    dependencies:
    - AccountService.set_shortcuts, template shortcuts.html
    output arguments:
    The page of the shortcuts, or a redirect to it after switching
    """
    if request.method == "POST":
        value = request.form.get("enabled")
        if value not in ("0", "1"):
            abort(400)
        enabled = value == "1"
        services().accounts.set_shortcuts(g.user.id, enabled)
        flash(SHORTCUTS_ON if enabled else SHORTCUTS_OFF, "info")
        return redirect(url_for("auth.shortcuts"))
    return render_template("shortcuts.html")
