"""
Register of vital signs (US-09, D04, D05).

Doctors and medical assistants record and correct measurements
(table 7); the administration has no access.
"""

from flask import Blueprint, abort, g, render_template, request, url_for
from werkzeug.wrappers import Response

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.web.access import requires
from praxisrecall.web.context import services
from praxisrecall.web.filters import format_decimal
from praxisrecall.web.record_forms import (
    confirm,
    entry_form,
    form_version,
    now_text,
    submitted,
    today_text,
)

bp = Blueprint(
    "vitals", __name__, url_prefix="/patienten/<int:patient_id>/vitalwerte"
)

FIELDS = (
    "measured_on",
    "measured_time",
    "height_cm",
    "weight_kg",
    "systolic",
    "diastolic",
)


def _fields() -> list[dict]:
    """
    Describe the fields of a measurement (table 6).

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Field descriptions (list of dict)
    """
    return [
        {"name": "measured_on", "label": "Gemessen am", "date": True},
        {"name": "measured_time", "label": "Uhrzeit", "time": True},
        {
            "name": "height_cm",
            "label": "Größe in cm",
            "required": False,
            "maxlength": 6,
            "hint": "40 bis 250, Dezimalkomma möglich",
            "inputmode": "decimal",
        },
        {
            "name": "weight_kg",
            "label": "Gewicht in kg",
            "required": False,
            "maxlength": 6,
            "hint": "2 bis 400, Dezimalkomma möglich",
            "inputmode": "decimal",
        },
        {
            "name": "systolic",
            "label": "Blutdruck systolisch in mmHg",
            "required": False,
            "maxlength": 3,
            "hint": "nur zusammen mit dem diastolischen Wert",
            "inputmode": "numeric",
        },
        {
            "name": "diastolic",
            "label": "Blutdruck diastolisch in mmHg",
            "required": False,
            "maxlength": 3,
            "inputmode": "numeric",
        },
    ]


@bp.get("")
@requires(Permission.MEDICAL_READ)
def register(patient_id: int) -> str:
    """
    Show all measurements with BMI and marks (US-09).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - VitalsService.register (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        opened = services().vitals.register(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "record_vitals.html", record=opened.header, register=opened
    )


@bp.route("/neu", methods=["GET", "POST"])
@requires(Permission.VACCINATION_VITALS_WRITE)
def create(patient_id: int) -> str | Response:
    """
    Record a measurement (D05, US-09).

    input arguments:
    - patient_id: primary key of the patient (form fields of the
      measurement)
    dependencies:
    - VitalsService.create
    output arguments:
    The form, or a redirect to the register after saving
    """
    values = {"measured_on": today_text(), "measured_time": now_text()}
    errors = {}
    if request.method == "POST":
        values = submitted(FIELDS)
        try:
            services().vitals.create(g.user.id, patient_id, values)
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            return confirm(
                "vitals.register",
                patient_id,
                "Die Vitalwerte wurden gespeichert.",
            )
    return entry_form(
        patient_id,
        AccessAction.VIEWED_VITALS,
        "Vitalwerte erfassen",
        _fields(),
        values,
        errors,
        url_for("vitals.register", patient_id=patient_id),
    )


@bp.route("/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.VACCINATION_VITALS_WRITE)
def edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct a measurement (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the measurement (form fields, version)
    dependencies:
    - VitalsService.update
    output arguments:
    The form, or a redirect to the register after saving
    """
    vitals = services().vitals
    try:
        stored = vitals.measurement(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    local = to_local(stored.measured_at)
    values = {
        "measured_on": local.strftime("%d.%m.%Y"),
        "measured_time": local.strftime("%H:%M"),
        "height_cm": format_decimal(stored.height_cm, trim=True, empty=""),
        "weight_kg": format_decimal(stored.weight_kg, trim=True, empty=""),
        "systolic": str(stored.systolic or ""),
        "diastolic": str(stored.diastolic or ""),
    }
    errors, error, version, own_input = {}, None, stored.version, None
    if request.method == "POST":
        entered = submitted(FIELDS)
        try:
            vitals.update(
                g.user.id, patient_id, entry_id, form_version(), entered
            )
        except ValidationError as failure:
            values, errors = entered, failure.field_errors
            version = request.form.get("version", "")
        except ConcurrentModificationError as failure:
            error, own_input = failure.message, entered
        else:
            return confirm(
                "vitals.register",
                patient_id,
                "Die Vitalwerte wurden gespeichert.",
            )
    return entry_form(
        patient_id,
        AccessAction.VIEWED_VITALS,
        "Vitalwerte bearbeiten",
        _fields(),
        values,
        errors,
        url_for("vitals.register", patient_id=patient_id),
        version=version,
        error=error,
        own_input=own_input,
    )
