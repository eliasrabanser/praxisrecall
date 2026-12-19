"""
Administration dialogs: user accounts (D11) and access protocol (D13).

Both dialogs are reserved to the administration (requirements document,
table 7) and contain no medical content.
"""

from datetime import date, timedelta

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from praxisrecall.domain.accounts import TITLES
from praxisrecall.domain.clock import local_day_start
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.roles import Role
from praxisrecall.services.audit_service import AccessLogPage
from praxisrecall.services.user_admin_service import AccountView
from praxisrecall.web.access import requires
from praxisrecall.web.conflicts import differences
from praxisrecall.web.context import services

bp = Blueprint("admin", __name__, url_prefix="/verwaltung")

_MSG_DATE = "Bitte ein gültiges Datum eingeben."
_MSG_PERIOD = "Das Ende des Zeitraums darf nicht vor dem Beginn liegen."


def _role_from_form(value: str) -> Role | None:
    """
    Read the selected role of a form.

    input arguments:
    - value: submitted value of the role field
    dependencies:
    - none
    output arguments:
    The role, or None if nothing valid was selected
    """
    try:
        return Role(value)
    except ValueError:
        return None


def _role_options() -> list[tuple[str, str]]:
    """
    List the roles for a selection field.

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Pairs of stored value and German label (list)
    """
    return [(role.value, role.label) for role in Role]


def _title_options() -> list[tuple[str, str]]:
    """
    List the academic titles for a selection field (Ä-28).

    input arguments:
    - none
    dependencies:
    - TITLES
    output arguments:
    Pairs of stored value and label (list); "Keine Angabe" is the
    empty option of the field
    """
    return [(title, title) for title in TITLES]


def _names_from_form() -> tuple[str | None, str, str]:
    """
    Read title, first and last name of the account form.

    input arguments:
    - none (form fields title, first_name, last_name)
    dependencies:
    - none
    output arguments:
    Tuple of title (or None), first name and last name
    """
    return (
        request.form.get("title", "").strip() or None,
        request.form.get("first_name", ""),
        request.form.get("last_name", ""),
    )


def _load_account(user_id: int) -> AccountView:
    """
    Load an account or answer with "not found".

    input arguments:
    - user_id: primary key of the account
    dependencies:
    - UserAdministrationService.account
    output arguments:
    View of the account; aborts with HTTP 404
    """
    try:
        return services().users.account(user_id)
    except NotFoundError:
        abort(404)


def _form_of(account: AccountView) -> dict:
    """
    Fill the edit form with the stored values of an account.

    input arguments:
    - account: view of the account
    dependencies:
    - none
    output arguments:
    Form values (dict)
    """
    return {
        "title": account.title or "",
        "first_name": account.first_name,
        "last_name": account.last_name,
        "role": account.role.value,
        "active": account.active,
        "version": account.version,
    }


def _compared_fields() -> list[dict]:
    """
    Describe the fields of an account for the comparison after a conflict.

    input arguments:
    - none
    dependencies:
    - _title_options, _role_options
    output arguments:
    Field descriptions in the order of the edit form (list of dict)
    """
    return [
        {"name": "title", "label": "Titel", "options": _title_options()},
        {"name": "first_name", "label": "Vorname"},
        {"name": "last_name", "label": "Nachname"},
        {"name": "role", "label": "Rolle", "options": _role_options()},
        {"name": "active", "label": "Konto aktiv", "check": True},
    ]


def _parse_version(value: str) -> int:
    """
    Read the version field of a form; invalid values cause a conflict.

    input arguments:
    - value: submitted version
    dependencies:
    - none
    output arguments:
    Version (int), -1 if invalid
    """
    return int(value) if value.isdigit() else -1


def _edit_page(
    account, form, errors=None, error=None, reset_errors=None, conflict=None
):
    """
    Render the edit dialog of an account.

    input arguments:
    - account: view of the account
    - form: form values
    - errors: message per field of the edit form
    - error: message of a conflict, or None
    - reset_errors: message per field of the password form
    - conflict: fields in which the current state differs from the
      own input after a rejected save (GR-08), or None
    dependencies:
    - template user_form.html
    output arguments:
    The rendered page (HTML)
    """
    return render_template(
        "user_form.html",
        creating=False,
        account=account,
        form=form,
        errors=errors or {},
        error=error,
        conflict=conflict,
        reset_errors=reset_errors or {},
        roles=_role_options(),
        titles=_title_options(),
    )


@bp.get("/benutzer")
@requires(Permission.USER_ADMINISTRATION)
def users() -> str:
    """
    List all user accounts (D11).

    input arguments:
    - none
    dependencies:
    - UserAdministrationService.accounts, template users.html
    output arguments:
    The rendered list (HTML)
    """
    return render_template("users.html", accounts=services().users.accounts())


@bp.route("/benutzer/neu", methods=["GET", "POST"])
@requires(Permission.USER_ADMINISTRATION)
def user_new() -> str | Response:
    """
    Create a user account with initial password (US-17).

    input arguments:
    - none (form fields title, first_name, last_name, role,
      initial_password)
    dependencies:
    - UserAdministrationService.create_account
    output arguments:
    The form, or a redirect to the list after saving
    """
    form = {"title": "", "first_name": "", "last_name": "", "role": ""}
    errors = {}
    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        try:
            account = services().users.create_account(
                g.user.id,
                *_names_from_form(),
                _role_from_form(form["role"]),
                request.form.get("initial_password", ""),
            )
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            flash(
                f"Das Konto für {account.display_name} wurde angelegt. "
                f"Benutzername: {account.username}. Bei der ersten "
                "Anmeldung muss das Initialpasswort geändert werden.",
                "info",
            )
            return redirect(url_for("admin.users"))
    return render_template(
        "user_form.html",
        creating=True,
        account=None,
        form=form,
        errors=errors,
        error=None,
        reset_errors={},
        roles=_role_options(),
        titles=_title_options(),
    )


@bp.route("/benutzer/<int:user_id>", methods=["GET", "POST"])
@requires(Permission.USER_ADMINISTRATION)
def user_edit(user_id: int) -> str | Response:
    """
    Change name, role and status of an account (US-17, GR-25).

    input arguments:
    - user_id: primary key of the account (form fields title,
      first_name, last_name, role, active, version)
    dependencies:
    - UserAdministrationService.update_account
    output arguments:
    The form, or a redirect to the list after saving
    """
    account = _load_account(user_id)
    if request.method == "GET":
        return _edit_page(account, _form_of(account))
    form = {
        "title": request.form.get("title", ""),
        "first_name": request.form.get("first_name", ""),
        "last_name": request.form.get("last_name", ""),
        "role": request.form.get("role", ""),
        "active": "active" in request.form,
        "version": request.form.get("version", ""),
    }
    try:
        changed = services().users.update_account(
            g.user.id,
            user_id,
            _parse_version(form["version"]),
            _names_from_form(),
            _role_from_form(form["role"]),
            form["active"],
        )
    except ValidationError as failure:
        return _edit_page(account, form, errors=failure.field_errors)
    except ConcurrentModificationError as failure:
        current = _load_account(user_id)
        stored = _form_of(current)
        return _edit_page(
            current,
            stored,
            error=failure.message,
            conflict=differences(_compared_fields(), stored, form),
        )
    except ConflictError as failure:
        return _edit_page(account, form, error=failure.message)
    message = "Die Änderungen wurden gespeichert."
    if changed.username != account.username:
        message += f" Der Benutzername lautet jetzt {changed.username}."
    flash(message, "info")
    return redirect(url_for("admin.users"))


@bp.post("/benutzer/<int:user_id>/passwort")
@requires(Permission.USER_ADMINISTRATION)
def user_password(user_id: int) -> str | Response:
    """
    Set a new initial password for an account (US-17).

    input arguments:
    - user_id: primary key of the account (form field initial_password)
    dependencies:
    - UserAdministrationService.reset_password
    output arguments:
    The edit page with messages, or a redirect to it after saving
    """
    account = _load_account(user_id)
    try:
        services().users.reset_password(
            g.user.id, user_id, request.form.get("initial_password", "")
        )
    except ValidationError as failure:
        return _edit_page(
            account, _form_of(account), reset_errors=failure.field_errors
        )
    flash(
        "Das Initialpasswort wurde gesetzt. Bei der nächsten Anmeldung muss "
        "es geändert werden.",
        "info",
    )
    return redirect(url_for("admin.user_edit", user_id=user_id))


@bp.post("/benutzer/<int:user_id>/entsperren")
@requires(Permission.USER_ADMINISTRATION)
def user_unlock(user_id: int) -> Response:
    """
    Lift the lock of an account after failed logins (change Ä-01).

    input arguments:
    - user_id: primary key of the account (form field ziel: "liste"
      returns to the list, otherwise to the edit page)
    dependencies:
    - UserAdministrationService.unlock_account
    output arguments:
    Redirect to the list or the edit page
    """
    _load_account(user_id)
    if services().users.unlock_account(g.user.id, user_id):
        flash(
            "Die Sperre wurde aufgehoben. Die Anmeldung ist sofort wieder "
            "möglich.",
            "info",
        )
    else:
        flash("Das Konto ist nicht gesperrt.", "info")
    if request.form.get("ziel") == "liste":
        return redirect(url_for("admin.users"))
    return redirect(url_for("admin.user_edit", user_id=user_id))


def _parse_day(value: str, field: str, errors: dict) -> date | None:
    """
    Read a date of the filter form.

    input arguments:
    - value: submitted date in the format YYYY-MM-DD, or empty
    - field: name of the field for an error message
    - errors: dictionary that receives the error message
    dependencies:
    - none
    output arguments:
    The date, or None if empty or invalid
    """
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        errors[field] = _MSG_DATE
        return None


@bp.get("/zugriffsprotokoll")
@requires(Permission.ACCESS_LOG_READ)
def access_log() -> str:
    """
    Show the access protocol filtered by period and person (US-19, D13).

    input arguments:
    - none (query parameters von, bis, benutzer, seite)
    dependencies:
    - AuditService.entries, local_day_start
    output arguments:
    The rendered protocol (HTML)
    """
    filters = {key: request.args.get(key, "") for key in ("von", "bis")}
    filters["benutzer"] = request.args.get("benutzer", "")
    errors = {}
    first_day = _parse_day(filters["von"], "von", errors)
    last_day = _parse_day(filters["bis"], "bis", errors)
    if first_day and last_day and last_day < first_day:
        errors["bis"] = _MSG_PERIOD
    page_value = request.args.get("seite", "1")
    if errors:
        page = AccessLogPage(entries=[], page=1, has_next=False)
    else:
        page = services().audit.entries(
            user_id=int(filters["benutzer"])
            if filters["benutzer"].isdigit()
            else None,
            start=local_day_start(first_day) if first_day else None,
            end=local_day_start(last_day + timedelta(days=1))
            if last_day
            else None,
            page=int(page_value) if page_value.isdigit() else 1,
        )
    return render_template(
        "access_log.html",
        page=page,
        filters=filters,
        query={key: value for key, value in filters.items() if value},
        errors=errors,
        accounts=services().users.accounts(),
    )
