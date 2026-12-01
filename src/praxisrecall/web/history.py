"""
Change history of the record (US-18, D04 register, D06).

Only doctors read the history (table 7). It cannot be changed or
deleted; there is deliberately no route for that (US-18 AK 3).
"""

from flask import Blueprint, abort, g, render_template, request

from praxisrecall.domain.errors import NotFoundError
from praxisrecall.domain.permissions import Permission
from praxisrecall.web.access import requires
from praxisrecall.web.context import services

bp = Blueprint(
    "history", __name__, url_prefix="/patienten/<int:patient_id>/historie"
)


@bp.get("")
@requires(Permission.HISTORY_READ)
def record(patient_id: int) -> str:
    """
    Show all changes of a record, newest first (register of D04).

    input arguments:
    - patient_id: primary key of the patient (query parameter seite)
    dependencies:
    - HistoryService.record_history (records the access, NFA-03)
    output arguments:
    The rendered history (HTML)
    """
    page = request.args.get("seite", "1")
    try:
        history = services().history.record_history(
            g.user.id, patient_id, int(page) if page.isdigit() else 1
        )
    except NotFoundError:
        abort(404)
    return render_template(
        "record_history.html", record=history.header, history=history
    )


@bp.get("/<slug>/<int:entry_id>")
@requires(Permission.HISTORY_READ)
def entry(patient_id: int, slug: str, entry_id: int) -> str:
    """
    Show all versions of one entry (D06, US-18).

    input arguments:
    - patient_id: primary key of the patient
    - slug: kind of entry, e.g. "diagnose"
    - entry_id: primary key of the entry
    dependencies:
    - HistoryService.entry_history (records the access, NFA-03)
    output arguments:
    The rendered versions (HTML)
    """
    try:
        history = services().history.entry_history(
            g.user.id, patient_id, slug, entry_id
        )
    except NotFoundError:
        abort(404)
    return render_template(
        "entry_versions.html", record=history.header, history=history
    )
