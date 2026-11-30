"""
Views of the start area.

In the skeleton the start page shows the technical status of the
installation. It is replaced by the role-based start page (D02) in
iteration 1; the status information then moves to the administration.
"""

from flask import Blueprint, Response, jsonify, render_template

from praxisrecall import APP_NAME, __version__
from praxisrecall.web.context import services

bp = Blueprint("main", __name__)


@bp.get("/")
def index() -> str:
    """
    Show the status page of the installation.

    input arguments:
    - none
    dependencies:
    - SystemService.status, template index.html
    output arguments:
    The rendered start page (HTML)
    """
    status = services().system.status()
    return render_template("index.html", status=status)


@bp.get("/health")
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
