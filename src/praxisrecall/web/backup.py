"""
Data backup and restore (D14, NFA-17, AE-33).

The administration writes complete copies of the database to a backup
folder, preferably on another drive, and restores the data from one of
them. A restore saves the current state first, replaces all data and
ends every session, so that all persons log in again and work with the
restored data.
"""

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

from praxisrecall.domain.errors import (
    DomainError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.services.backup_service import FOLDER_FIELD
from praxisrecall.web.access import end_all_sessions, requires
from praxisrecall.web.context import services
from praxisrecall.web.filters import format_datetime, format_size

bp = Blueprint("backup", __name__, url_prefix="/verwaltung/datensicherung")

#: Values of the submit buttons of the overview.
ACTION_CREATE = "sichern"
ACTION_CHOOSE = "ordner"
#: Value of the confirmation check box before a restore.
CONFIRMED = "ja"
MSG_CONFIRM = (
    "Bitte bestätigen, dass alle Änderungen seit dieser Sicherung "
    "verloren gehen."
)


def _overview_page(folder_text: str | None = None, errors=None) -> str:
    """
    Render the dialog D14.

    input arguments:
    - folder_text: entered folder to show again, or None for the
      chosen one
    - errors: message per field of the form
    dependencies:
    - BackupService.overview, template backup.html
    output arguments:
    The rendered page (HTML)
    """
    overview = services().backups.overview()
    if folder_text is None:
        folder_text = str(overview.folder) if overview.folder else ""
    return render_template(
        "backup.html",
        overview=overview,
        folder=folder_text,
        errors=errors or {},
    )


def _confirmation_page(name: str, error: str | None = None) -> str:
    """
    Render the confirmation of a restore (D14).

    input arguments:
    - name: file name of the chosen backup
    - error: message of a failed attempt, or None
    dependencies:
    - BackupService.details, template backup_restore.html
    output arguments:
    The rendered page (HTML); aborts with HTTP 404 for unknown files
    """
    try:
        details = services().backups.details(name)
    except NotFoundError:
        abort(404)
    except DomainError as failure:
        flash(failure.message, "error")
        return _overview_page()
    return render_template(
        "backup_restore.html",
        details=details,
        error=error,
        confirm_error=error == MSG_CONFIRM,
    )


@bp.route("", methods=["GET", "POST"])
@requires(Permission.BACKUP)
def overview() -> str | Response:
    """
    Show the backups, choose the folder and create a backup (D14).

    input arguments:
    - none (form fields folder and aktion)
    dependencies:
    - BackupService.choose_folder, BackupService.create
    output arguments:
    The dialog, or a redirect to it after a successful action
    """
    if request.method == "GET":
        return _overview_page()
    folder_text = request.form.get(FOLDER_FIELD, "")
    try:
        services().backups.choose_folder(folder_text)
        if request.form.get("aktion") == ACTION_CREATE:
            backup = services().backups.create(g.user.id)
            flash(
                f"Sicherung {backup.name} erstellt "
                f"({format_size(backup.size)}).",
                "info",
            )
        else:
            flash("Sicherungsordner übernommen.", "info")
    except ValidationError as failure:
        return _overview_page(folder_text, failure.field_errors)
    except DomainError as failure:
        flash(failure.message, "error")
    return redirect(url_for("backup.overview"))


@bp.get("/wiederherstellen")
@requires(Permission.BACKUP)
def confirm_restore() -> str:
    """
    Show a backup and ask for the confirmation of the restore (D14).

    input arguments:
    - none (query parameter datei)
    dependencies:
    - _confirmation_page
    output arguments:
    The confirmation page (HTML)
    """
    return _confirmation_page(request.args.get("datei", ""))


@bp.post("/wiederherstellen")
@requires(Permission.BACKUP)
def restore() -> str | Response:
    """
    Restore the data from a backup and end all sessions (NFA-17).

    input arguments:
    - none (form fields datei and bestaetigung)
    dependencies:
    - BackupService.restore, end_all_sessions
    output arguments:
    A redirect to the login, or the confirmation page with the reason
    why the restore did not take place
    """
    name = request.form.get("datei", "")
    if request.form.get("bestaetigung") != CONFIRMED:
        return _confirmation_page(name, MSG_CONFIRM)
    try:
        result = services().backups.restore(g.user.id, name)
    except NotFoundError:
        abort(404)
    except DomainError as failure:
        return _confirmation_page(name, failure.message)
    end_all_sessions()
    flash(
        "Der Datenbestand wurde aus der Sicherung vom "
        f"{format_datetime(result.restored.created_at)} wiederhergestellt. "
        "Der Stand davor liegt als Sicherung im Sicherungsordner. Bitte "
        "erneut anmelden.",
        "info",
    )
    return redirect(url_for("auth.login"))
