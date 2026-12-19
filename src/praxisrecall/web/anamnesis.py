"""
Register "Anamnese" with risk factors and family history (D04, D05).

Doctors and medical assistants record smoking and alcohol with the
beginning since which an amount applies (US-24, Ä-37) and the diseases
of relatives (US-25, Ä-38); the administration has no access (table 7).
"""

from flask import Blueprint, abort, g, render_template, request, url_for
from werkzeug.wrappers import Response

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.family_history import (
    CONDITION_GROUPS,
    MAX_DESIGNATION_LENGTH,
    RELATIVE_GROUPS,
    FamilyCondition,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.risk_factors import RiskKind, since_text
from praxisrecall.services.family_history_service import MSG_LIFTED
from praxisrecall.web.access import requires
from praxisrecall.web.context import services
from praxisrecall.web.record_forms import (
    confirm,
    entry_form,
    form_version,
    rejected,
    submitted,
    today_text,
)

bp = Blueprint(
    "anamnesis", __name__, url_prefix="/patienten/<int:patient_id>/anamnese"
)

FIELDS = ("amount", "since")
FAMILY_FIELDS = ("relative", "condition", "designation", "onset_age")
MSG_FAMILY_SAVED = "Die Angabe zur Familienanamnese wurde gespeichert."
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


def _family_fields() -> list[dict]:
    """
    Describe the fields of an entry of the family history (table 6).

    input arguments:
    - none
    dependencies:
    - RELATIVE_GROUPS, CONDITION_GROUPS
    output arguments:
    Field descriptions (list of dict)
    """
    return [
        {
            "name": "relative",
            "label": "Verwandtschaft",
            "groups": RELATIVE_GROUPS,
        },
        {
            "name": "condition",
            "label": "Erkrankung",
            "groups": CONDITION_GROUPS,
        },
        {
            "name": "designation",
            "label": "Bezeichnung",
            "required": False,
            "maxlength": MAX_DESIGNATION_LENGTH,
            "hint": "Bei „Andere Erkrankung“ Pflicht, sonst freiwillig, "
            "z. B. „Typ 2“",
        },
        {
            "name": "onset_age",
            "label": "Erkrankungsalter",
            "required": False,
            "maxlength": 3,
            "inputmode": "numeric",
            "hint": "In Jahren, falls bekannt; ein geschätztes Alter genügt",
        },
    ]


def _message(kind: RiskKind) -> str:
    """Return the confirmation after saving an entry of a kind."""
    return f"Die Angabe zum {kind.label} wurde gespeichert."


def _register(patient_id: int, action_errors=None) -> str:
    """
    Render the register "Anamnese" (US-24, US-25).

    input arguments:
    - patient_id: primary key of the patient
    - action_errors: German message per lifted entry, or None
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
        "record_anamnesis.html",
        record=opened.header,
        register=opened,
        action_errors=action_errors or {},
        today=today_text(),
    )


@bp.get("")
@requires(Permission.MEDICAL_READ)
def register(patient_id: int) -> str:
    """
    Show the risk factors and the family history (US-24, US-25).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register(patient_id)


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
    errors, error, version, own_input = {}, None, stored.version, None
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
            error, own_input = failure.message, entered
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
        own_input=own_input,
    )


@bp.route("/familie/neu", methods=["GET", "POST"])
@requires(Permission.FAMILY_HISTORY_WRITE)
def family_new(patient_id: int) -> str | Response:
    """
    Record a disease of a relative (D05, US-25, GR-40, GR-41).

    input arguments:
    - patient_id: primary key of the patient (form fields relative,
      condition, designation, onset_age)
    dependencies:
    - FamilyHistoryService.create
    output arguments:
    The form, or a redirect to the register after saving
    """
    values, errors = {}, {}
    if request.method == "POST":
        values = submitted(FAMILY_FIELDS)
        try:
            services().family.create(g.user.id, patient_id, values)
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            return confirm("anamnesis.register", patient_id, MSG_FAMILY_SAVED)
    return entry_form(
        patient_id,
        AccessAction.VIEWED_ANAMNESIS,
        "Erkrankung in der Familie erfassen",
        _family_fields(),
        values,
        errors,
        url_for("anamnesis.register", patient_id=patient_id),
        template="family_history_form.html",
    )


@bp.route("/familie/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.FAMILY_HISTORY_WRITE)
def family_edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct an active entry of the family history (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the entry (form fields, version)
    dependencies:
    - FamilyHistoryService.update
    output arguments:
    The form, or a redirect to the register after saving or if the
    entry is lifted
    """
    family = services().family
    try:
        stored = family.entry(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    if stored.condition is FamilyCondition.NONE_KNOWN:
        abort(404)
    values = {
        "relative": stored.relative.value,
        "condition": stored.condition.value,
        "designation": stored.designation or "",
        "onset_age": "" if stored.onset_age is None else str(stored.onset_age),
    }
    errors, error, version, own_input = {}, None, stored.version, None
    if request.method == "POST":
        entered = submitted(FAMILY_FIELDS)
        try:
            family.update(
                g.user.id, patient_id, entry_id, form_version(), entered
            )
        except ValidationError as failure:
            values, errors = entered, failure.field_errors
            version = request.form.get("version", "")
        except ConcurrentModificationError as failure:
            error, own_input = failure.message, entered
        except ConflictError as failure:
            return rejected("anamnesis.register", patient_id, failure)
        else:
            return confirm("anamnesis.register", patient_id, MSG_FAMILY_SAVED)
    elif stored.lifted_on is not None:
        return rejected(
            "anamnesis.register",
            patient_id,
            ConflictError(MSG_LIFTED),
        )
    return entry_form(
        patient_id,
        AccessAction.VIEWED_ANAMNESIS,
        "Angabe zur Familienanamnese bearbeiten",
        _family_fields(),
        values,
        errors,
        url_for("anamnesis.register", patient_id=patient_id),
        template="family_history_form.html",
        version=version,
        error=error,
        own_input=own_input,
    )


@bp.post("/familie/keine-bekannt")
@requires(Permission.FAMILY_HISTORY_WRITE)
def family_none_known(patient_id: int) -> Response:
    """
    Document that no diseases in the family are known (US-25, GR-41).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - FamilyHistoryService.record_none_known
    output arguments:
    Redirect to the register
    """
    try:
        services().family.record_none_known(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    except ConflictError as failure:
        return rejected("anamnesis.register", patient_id, failure)
    return confirm(
        "anamnesis.register", patient_id, "„Keine bekannt“ wurde dokumentiert."
    )


@bp.post("/familie/<int:entry_id>/aufheben")
@requires(Permission.FAMILY_HISTORY_WRITE)
def family_lift(patient_id: int, entry_id: int) -> str | Response:
    """
    Lift an entry of the family history with a date (US-25, GR-41).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the entry (form fields datum, version)
    dependencies:
    - FamilyHistoryService.lift
    output arguments:
    The register with a message, or a redirect to it
    """
    try:
        services().family.lift(
            g.user.id,
            patient_id,
            entry_id,
            form_version(),
            request.form.get("datum", ""),
        )
    except NotFoundError:
        abort(404)
    except ValidationError as failure:
        return _register(patient_id, failure.field_errors)
    except (ConflictError, ConcurrentModificationError) as failure:
        return rejected("anamnesis.register", patient_id, failure)
    return confirm(
        "anamnesis.register", patient_id, "Die Angabe wurde aufgehoben."
    )
