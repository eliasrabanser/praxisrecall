"""
Rule administration (D12, US-16).

The administration lists, creates and changes recall rules. Above the
form the rule is repeated as a sentence; the preview shows how many
persons the rule affects before it is saved (numbers only).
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

from praxisrecall.domain.appointments import AppointmentKind
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.patients import Sex
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.recall import (
    LEAD_DAYS,
    RuleData,
    age_text,
    condition_text,
    interval_text,
    rule_sentence,
)
from praxisrecall.services.rule_service import RULE_FIELDS
from praxisrecall.web.access import requires
from praxisrecall.web.conflicts import differences
from praxisrecall.web.context import services

bp = Blueprint("rules", __name__, url_prefix="/verwaltung/regeln")

#: Text fields of the form D12.
FIELDS = (
    "name",
    "measure_code",
    "min_age",
    "max_age",
    "sex",
    "icd10_prefix",
    "interval_months",
    "appointment_kind",
)
#: Check boxes of the form D12.
FLAGS = ("one_time", "due_without_prior_event", "active")


def _form_of(data: RuleData) -> dict[str, str]:
    """
    Convert the content of a rule into form values.

    input arguments:
    - data: content of the rule
    dependencies:
    - none
    output arguments:
    Form values (dict)
    """
    return {
        "name": data.name,
        "measure_code": data.measure_code,
        "min_age": str(data.min_age),
        "max_age": "" if data.max_age is None else str(data.max_age),
        "sex": data.sex.value if data.sex else "",
        "icd10_prefix": data.icd10_prefix or "",
        "interval_months": (
            "" if data.interval_months is None else str(data.interval_months)
        ),
        "appointment_kind": data.appointment_kind.value,
        "one_time": "1" if data.one_time else "",
        "due_without_prior_event": "1" if data.due_without_prior_event else "",
        "active": "1" if data.active else "",
    }


def _entered() -> dict[str, str]:
    """
    Read the form values of D12 from the request.

    input arguments:
    - none (form fields of FIELDS and FLAGS)
    dependencies:
    - none
    output arguments:
    Form values (dict); check boxes "1" if set, otherwise ""
    """
    values = {field: request.form.get(field, "").strip() for field in FIELDS}
    for flag in FLAGS:
        values[flag] = "1" if request.form.get(flag) == "1" else ""
    return values


def _compared_fields() -> list[dict]:
    """
    Describe the fields of D12 for the comparison after a conflict.

    input arguments:
    - none
    dependencies:
    - RULE_FIELDS of the change history of rules, FLAGS
    output arguments:
    Field descriptions with name, label, the options of the selection
    fields and check for the check boxes (list of dict)
    """
    options = {
        "sex": [(item.value, item.label) for item in Sex],
        "appointment_kind": [
            (item.value, item.label) for item in AppointmentKind
        ],
    }
    return [
        {
            "name": name,
            "label": label,
            "options": options.get(name),
            "check": name in FLAGS,
        }
        for name, label in RULE_FIELDS.items()
    ]


def _page(
    rule, form, errors=None, data=None, error=None, conflict=None
) -> str:
    """
    Render the form of a rule with sentence and preview (D12).

    input arguments:
    - rule: stored rule (RuleView), or None for a new rule
    - form: form values
    - errors: messages per field, or None
    - data: checked content for sentence and preview, or None
    - error: message above the form, or None
    - conflict: fields in which the current state differs from the
      own input after a rejected save (GR-08), or None
    dependencies:
    - RuleService.preview, RuleService.code_suggestions, rule_sentence
    output arguments:
    The rendered page (HTML)
    """
    return render_template(
        "rule_form.html",
        rule=rule,
        form=form,
        errors=errors or {},
        error=error,
        conflict=conflict,
        sentence=rule_sentence(data) if data else None,
        preview=services().rules.preview(data) if data else None,
        entered=request.method == "POST",
        lead_days=LEAD_DAYS,
        sex_options=[(item.value, item.label) for item in Sex],
        kind_options=[(item.value, item.label) for item in AppointmentKind],
        codes=services().rules.code_suggestions(),
    )


@bp.get("")
@requires(Permission.RULE_ADMINISTRATION)
def overview() -> str:
    """
    List the recall rules (D12).

    input arguments:
    - none
    dependencies:
    - RuleService.rules
    output arguments:
    The rendered list (HTML)
    """
    return render_template(
        "rules.html",
        rules=services().rules.rules(),
        age_text=age_text,
        condition_text=condition_text,
        interval_text=interval_text,
    )


def _submit(rule, save) -> str | Response:
    """
    Handle a submitted form: save it or compute the preview (D12).

    input arguments:
    - rule: stored rule (RuleView), or None for a new rule
    - save: function that stores the checked values and returns the
      primary key of the rule
    dependencies:
    - RuleService.checked, _page
    output arguments:
    The form again, or a redirect to the list after saving
    """
    form = _entered()
    try:
        data = services().rules.checked(form)
    except ValidationError as failure:
        return _page(rule, form, failure.field_errors)
    if request.form.get("aktion") == "vorschau":
        return _page(rule, form, data=data)
    try:
        save(form)
    except ValidationError as failure:
        return _page(rule, form, failure.field_errors)
    except ConcurrentModificationError as failure:
        current = services().rules.rule(rule.id)
        stored = _form_of(current.data)
        return _page(
            current,
            stored,
            data=current.data,
            error=failure.message,
            conflict=differences(_compared_fields(), stored, form),
        )
    flash(f"Die Regel „{data.name}“ wurde gespeichert.", "info")
    return redirect(url_for("rules.overview"))


@bp.route("/neu", methods=["GET", "POST"])
@requires(Permission.RULE_ADMINISTRATION)
def new_rule() -> str | Response:
    """
    Create a recall rule (D12, US-16 AK 1).

    input arguments:
    - none (form fields, aktion "speichern" or "vorschau")
    dependencies:
    - RuleService.create, _submit
    output arguments:
    The form, or a redirect to the list after saving
    """
    if request.method == "GET":
        return _page(None, {"active": "1"})
    return _submit(None, lambda form: services().rules.create(g.user.id, form))


@bp.route("/<int:rule_id>", methods=["GET", "POST"])
@requires(Permission.RULE_ADMINISTRATION)
def edit_rule(rule_id: int) -> str | Response:
    """
    Change, activate or deactivate a recall rule (D12, US-16 AK 2 to 4).

    input arguments:
    - rule_id: primary key of the rule (form fields, version, aktion)
    dependencies:
    - RuleService.rule, RuleService.update, _submit
    output arguments:
    The form, or a redirect to the list after saving
    """
    try:
        rule = services().rules.rule(rule_id)
    except NotFoundError:
        abort(404)
    if request.method == "GET":
        return _page(rule, _form_of(rule.data), data=rule.data)
    version = request.form.get("version", "")
    if not version.isdigit():
        abort(400)
    return _submit(
        rule,
        lambda form: services().rules.update(
            g.user.id, rule_id, int(version), form
        ),
    )
