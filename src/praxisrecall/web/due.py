"""
Overview of due measures (D09, US-14).

Opening the overview starts the recall check for all persons; a filter
bar narrows the list to one category. Appointments are booked from the
list directly (US-15).
"""

from flask import Blueprint, g, render_template, request

from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.recall import DueFilter
from praxisrecall.web.access import requires
from praxisrecall.web.context import services

bp = Blueprint("due", __name__, url_prefix="/faelligkeiten")


def _category() -> DueFilter:
    """
    Read the selected category from the address.

    input arguments:
    - none (parameter filter)
    dependencies:
    - none
    output arguments:
    Selected category; "Alle" for missing or unknown values
    """
    value = request.args.get("filter", "")
    known = {item.value for item in DueFilter}
    return DueFilter(value) if value in known else DueFilter.ALL


def _page() -> int:
    """
    Read the number of the page from the address.

    input arguments:
    - none (parameter seite)
    dependencies:
    - none
    output arguments:
    Number of the page, 1 for missing or invalid values
    """
    value = request.args.get("seite", "")
    return int(value) if value.isdigit() and int(value) > 0 else 1


@bp.get("")
@requires(Permission.DUE_LIST)
def overview() -> str:
    """
    Show the overview of due measures (D09).

    input arguments:
    - none (parameters filter and seite)
    dependencies:
    - RecallService.due_list (runs the recall check, NFA-03 entry)
    output arguments:
    The rendered overview (HTML)
    """
    listing = services().recall.due_list(g.user.id, _category(), _page())
    return render_template("due_list.html", listing=listing)
