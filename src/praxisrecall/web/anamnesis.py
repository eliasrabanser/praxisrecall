"""
Register "Anamnese" with the risk factors (US-24, D04, D05, Ä-37).

Doctors and medical assistants record smoking and alcohol with the
beginning since which an amount applies; the administration has no
access (table 7). The register is meant to take the family history of
US-25 as well.
"""

from flask import Blueprint, abort, g, render_template, request, url_for
from werkzeug.wrappers import Response

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.risk_factors import RiskKind, since_text
from praxisrecall.web.access import requires
from praxisrecall.web.context import services
from praxisrecall.web.record_forms import (
    confirm,
    entry_form,
    form_version,
    submitted,
)

bp = Blueprint(
    "anamnesis", __name__, url_prefix="/patienten/<int:patient_id>/anamnese"
)

FIELDS = ("amount", "since")
#: Kinds by the part of the address that names them.
KINDS = {kind.slug: kind for kind in RiskKind}
#: Help for the amount of each kind (table 6, Ä-37).
AMOUNT_HINTS = {
    RiskKind.SMOKING: "0 bis 100; 0, wenn die Person nicht raucht",
    RiskKind.ALCOHOL: (
        "0 bis 200; 1 Standardglas sind etwa 0,25 l Bier, 0,1 l Wein "
        "oder 4 cl Spirituose"
    ),
}


def _fields(kind: RiskKind) -> list[dict]:
    """
    Describe the fields of an entry of a risk factor (table 6).

    input arguments:
    - kind: smoking or alcohol
    dependencies:
    - AMOUNT_HINTS
    output arguments:
    Field descriptions (list of dict)
    """
    return [
        {
            "name": "amount",
            "label": kind.unit,
            "maxlength": 3,
            "hint": AMOUNT_HINTS[kind],
            "inputmode": "numeric",
        },
        {
            "name": "since",
            "label": "Seit",
            "required": False,
            "maxlength": 10,
            "placeholder": "JJJJ, MM.JJJJ oder TT.MM.JJJJ",
            "hint": "Jahr, Monat oder Tag; leer bei 0 seit Geburt (nie)",
        },
    ]


def _message(kind: RiskKind) -> str:
    """Return the confirmation after saving an entry of a kind."""
    return f"Die Angabe zum {kind.label} wurde gespeichert."


@bp.get("")
@requires(Permission.MEDICAL_READ)
def register(patient_id: int) -> str:
    """
    Show state, course and pack years of the risk factors (US-24).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - RiskFactorService.register (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        opened = services().risks.register(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "record_anamnesis.html", record=opened.header, register=opened
    )


@bp.route("/<slug>/neu", methods=["GET", "POST"])
@requires(Permission.RISK_FACTOR_WRITE)
def create(patient_id: int, slug: str) -> str | Response:
    """
    Record a new entry of smoking or alcohol (D05, US-24).

    input arguments:
    - patient_id: primary key of the patient
    - slug: "rauchen" or "alkohol" (form fields amount and since)
    dependencies:
    - RiskFactorService.create
    output arguments:
    The form, or a redirect to the register after saving
    """
    kind = KINDS.get(slug)
    if kind is None:
        abort(404)
    values, errors = {}, {}
    if request.method == "POST":
        values = submitted(FIELDS)
        try:
            services().risks.create(g.user.id, patient_id, kind, values)
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            return confirm("anamnesis.register", patient_id, _message(kind))
    return entry_form(
        patient_id,
        AccessAction.VIEWED_ANAMNESIS,
        f"{kind.label} erfassen",
        _fields(kind),
        values,
        errors,
        url_for("anamnesis.register", patient_id=patient_id),
        template="risk_factor_form.html",
        kind=kind,
    )


@bp.route("/risikofaktoren/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.RISK_FACTOR_WRITE)
def edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct an entry of a risk factor (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the entry (form fields, version)
    dependencies:
    - RiskFactorService.update
    output arguments:
    The form, or a redirect to the register after saving
    """
    risks = services().risks
    try:
        stored = risks.entry(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    kind = stored.kind
    values = {"amount": str(stored.amount), "since": since_text(stored.since)}
    errors, error, version = {}, None, stored.version
    if request.method == "POST":
        entered = submitted(FIELDS)
        try:
            risks.update(
                g.user.id, patient_id, entry_id, form_version(), entered
            )
        except ValidationError as failure:
            values, errors = entered, failure.field_errors
            version = request.form.get("version", "")
        except ConcurrentModificationError as failure:
            error = failure.message
        else:
            return confirm("anamnesis.register", patient_id, _message(kind))
    return entry_form(
        patient_id,
        AccessAction.VIEWED_ANAMNESIS,
        f"{kind.label} bearbeiten",
        _fields(kind),
        values,
        errors,
        url_for("anamnesis.register", patient_id=patient_id),
        template="risk_factor_form.html",
        kind=kind,
        version=version,
        error=error,
    )
