"""
Start page, system status and health check (D02).

The start page depends on the role: doctors and medical assistants see
the day, the administration sees the administration functions (D02).
"""

from flask import Blueprint, Response, g, jsonify, render_template

from praxisrecall import APP_NAME, __version__
from praxisrecall.domain.permissions import Permission, has_permission
from praxisrecall.domain.recall import DueFilter
from praxisrecall.domain.roles import Role
from praxisrecall.web.access import login_required, public, requires
from praxisrecall.web.context import services

bp = Blueprint("main", __name__)


@bp.get("/")
@login_required
def index() -> str:
    """
    Show the role-dependent start page (D02).

    The numbers of due measures stem from the stored hints and start no
    recall check of their own (NFA-15).

    input arguments:
    - none
    dependencies:
    - CalendarService.day_list, RecallService.counts, template start.html
    output arguments:
    The rendered start page (HTML)
    """
    calendar = services().calendar
    clinical = has_permission(g.user.role, Permission.CALENDAR_READ)
    doctor = g.user.role is Role.DOCTOR
    due = has_permission(g.user.role, Permission.DUE_LIST)
    counts = services().recall.counts() if due else {}
    return render_template(
        "start.html",
        administration=g.user.role is Role.ADMINISTRATION,
        today=services().clock(),
        local_today=calendar.today(),
        appointments=calendar.day_list(
            calendar.today(), g.user.id if doctor else None
        )
        if clinical
        else [],
        show_doctor=not doctor,
        due_counts=counts,
        due_total=counts.get(DueFilter.ALL, 0),
        due_filters=[item for item in DueFilter if item is not DueFilter.ALL],
    )


@bp.get("/system")
@requires(Permission.SYSTEM_STATUS)
def system_status() -> str:
    """
    Show the technical status of the installation.

    input arguments:
    - none
    dependencies:
    - SystemService.status, template system.html
    output arguments:
    The rendered status page (HTML)
    """
    return render_template("system.html", status=services().system.status())


@bp.get("/health")
@public
def health() -> Response:
    """
    Report that PraxisRecall is running (used by the launcher, AE-07).

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    JSON object with application name, version and status
    """
    return jsonify(app=APP_NAME, version=__version__, status="ok")
