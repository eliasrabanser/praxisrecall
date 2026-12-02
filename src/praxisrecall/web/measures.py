"""
Registers of vaccinations and examinations (US-10, US-11, D04, D05).

Doctors and medical assistants document vaccinations; examinations are
documented by doctors only and are read-only for medical assistants
(table 7).
"""

from flask import Blueprint, abort, g, render_template, request, url_for
from werkzeug.wrappers import Response

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.measures import suggestions
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.roles import Role
from praxisrecall.web.access import requires
from praxisrecall.web.context import services
from praxisrecall.web.record_forms import (
    confirm,
    entry_form,
    form_version,
    submitted,
    today_text,
)

bp = Blueprint("measures", __name__, url_prefix="/patienten/<int:patient_id>")

VACCINATION_FIELDS = (
    "measure_code",
    "vaccine",
    "performed_on",
    "batch_number",
    "vaccinated_by",
    "external_source",
)
EXAM_FIELDS = ("measure_code", "performed_on", "result")


def _code_field(vaccination: bool) -> dict:
    """
    Describe the field of the measure code with suggestions (Ä-09).

    input arguments:
    - vaccination: True for vaccinations, False for examinations
    dependencies:
    - suggestions
    output arguments:
    Field description (dict)
    """
    return {
        "name": "measure_code",
        "label": "Maßnahme (Code)",
        "maxlength": 40,
        "suggestions": suggestions(vaccination),
        "hint": "z. B. IMPF_TETANUS" if vaccination else "z. B. VORS_CHECKUP",
    }


def _vaccination_fields() -> list[dict]:
    """
    Describe the fields of a vaccination (table 6, GR-32).

    input arguments:
    - none
    dependencies:
    - MeasureService.staff
    output arguments:
    Field descriptions (list of dict)
    """
    doctors = [
        (str(key), name)
        for key, name in services().measures.responsible_doctors()
    ]
    return [
        _code_field(True),
        {"name": "vaccine", "label": "Impfstoff"},
        {"name": "performed_on", "label": "Impfdatum", "date": True},
        {
            "name": "batch_number",
            "label": "Chargennummer",
            "required": False,
            "maxlength": 20,
            "hint": "Pflicht bei Impfungen der Praxis",
        },
        {
            "name": "vaccinated_by",
            "label": "Impfverantwortliche Ärzt:in",
            "options": doctors,
            "required": False,
            "empty": "externe Stelle (Feld „Externe Stelle“ ausfüllen)",
        },
        {
            "name": "external_source",
            "label": "Externe Stelle",
            "required": False,
            "maxlength": 100,
            "hint": "nur für Nachträge, z. B. laut Impfpass",
        },
    ]


def _exam_fields() -> list[dict]:
    """
    Describe the fields of an examination (table 6).

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Field descriptions (list of dict)
    """
    return [
        _code_field(False),
        {"name": "performed_on", "label": "Datum", "date": True},
        {
            "name": "result",
            "label": "Ergebnis",
            "multiline": True,
            "maxlength": 2000,
            "hint": "mehrzeilig, bis zu 2.000 Zeichen",
        },
    ]


def _register(view: str, method: str, patient_id: int) -> str:
    """
    Render the register of vaccinations or examinations.

    input arguments:
    - view: name of the template
    - method: name of the MeasureService method opening the register
    - patient_id: primary key of the patient
    dependencies:
    - MeasureService (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        opened = getattr(services().measures, method)(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(view, record=opened.header, register=opened)


def _save(kind, patient_id, entry_id, fields, values, title, version):
    """
    Create or correct a vaccination or an examination.

    input arguments:
    - kind: "vaccination" or "exam"
    - patient_id: primary key of the patient
    - entry_id: primary key of the entry, or None when creating
    - fields: names of the form fields
    - values: values shown when the form opens
    - title: heading of the form
    - version: version of the stored entry, or None when creating
    dependencies:
    - MeasureService create and update methods
    output arguments:
    The form, or a redirect to the register after saving
    """
    register = (
        "measures.vaccinations" if kind == "vaccination" else "measures.exams"
    )
    describe = _vaccination_fields if kind == "vaccination" else _exam_fields
    measures = services().measures
    errors, error = {}, None
    if request.method == "POST":
        entered = submitted(fields)
        try:
            if entry_id is None:
                getattr(measures, f"create_{kind}")(
                    g.user.id, patient_id, entered
                )
            else:
                getattr(measures, f"update_{kind}")(
                    g.user.id, patient_id, entry_id, form_version(), entered
                )
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            values, errors = entered, failure.field_errors
            version = request.form.get("version", "") if entry_id else None
        except ConcurrentModificationError as failure:
            error = failure.message
        else:
            return confirm(
                register, patient_id, "Der Eintrag wurde gespeichert."
            )
    extra = {"error": error}
    if version is not None:
        extra["version"] = version
    view = (
        AccessAction.VIEWED_VACCINATIONS
        if kind == "vaccination"
        else AccessAction.VIEWED_EXAMS
    )
    return entry_form(
        patient_id,
        view,
        title,
        describe(),
        values,
        errors,
        url_for(register, patient_id=patient_id),
        **extra,
    )


@bp.get("/impfungen")
@requires(Permission.MEDICAL_READ)
def vaccinations(patient_id: int) -> str:
    """
    Show all vaccinations (US-10).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register("record_vaccinations.html", "vaccinations", patient_id)


def _preset_code() -> str:
    """
    Read the measure code preset by a hint with incomplete data (US-14).

    input arguments:
    - none (parameter code)
    dependencies:
    - none
    output arguments:
    Code in upper case, or "" without parameter
    """
    return request.args.get("code", "").strip().upper()[:40]


@bp.route("/impfungen/neu", methods=["GET", "POST"])
@requires(Permission.VACCINATION_VITALS_WRITE)
def vaccination_new(patient_id: int) -> str | Response:
    """
    Document a vaccination (D05, US-10).

    input arguments:
    - patient_id: primary key of the patient (form fields)
    dependencies:
    - _save
    output arguments:
    The form, or a redirect to the register after saving
    """
    doctor = g.user.role is Role.DOCTOR
    values = {
        "performed_on": today_text(),
        "vaccinated_by": str(g.user.id) if doctor else "",
        "measure_code": _preset_code(),
    }
    return _save(
        "vaccination",
        patient_id,
        None,
        VACCINATION_FIELDS,
        values,
        "Impfung dokumentieren",
        None,
    )


@bp.route("/impfungen/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.VACCINATION_VITALS_WRITE)
def vaccination_edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct a vaccination (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the vaccination (form fields, version)
    dependencies:
    - _save
    output arguments:
    The form, or a redirect to the register after saving
    """
    try:
        stored = services().measures.vaccination(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    values = {
        "measure_code": stored.measure_code,
        "vaccine": stored.vaccine,
        "performed_on": stored.performed_on.strftime("%d.%m.%Y"),
        "batch_number": stored.batch_number or "",
        "vaccinated_by": str(stored.vaccinated_by_id or ""),
        "external_source": stored.external_source or "",
    }
    return _save(
        "vaccination",
        patient_id,
        entry_id,
        VACCINATION_FIELDS,
        values,
        "Impfung bearbeiten",
        stored.version,
    )


@bp.get("/vorsorge")
@requires(Permission.MEDICAL_READ)
def exams(patient_id: int) -> str:
    """
    Show all preventive and follow-up examinations (US-11).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register("record_exams.html", "exams", patient_id)


@bp.route("/vorsorge/neu", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def exam_new(patient_id: int) -> str | Response:
    """
    Document an examination (D05, US-11).

    input arguments:
    - patient_id: primary key of the patient (form fields)
    dependencies:
    - _save
    output arguments:
    The form, or a redirect to the register after saving
    """
    return _save(
        "exam",
        patient_id,
        None,
        EXAM_FIELDS,
        {"performed_on": today_text(), "measure_code": _preset_code()},
        "Vorsorgeuntersuchung dokumentieren",
        None,
    )


@bp.route("/vorsorge/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def exam_edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct an examination (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the examination (form fields, version)
    dependencies:
    - _save
    output arguments:
    The form, or a redirect to the register after saving
    """
    try:
        stored = services().measures.exam(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    values = {
        "measure_code": stored.measure_code,
        "performed_on": stored.performed_on.strftime("%d.%m.%Y"),
        "result": stored.result,
    }
    return _save(
        "exam",
        patient_id,
        entry_id,
        EXAM_FIELDS,
        values,
        "Vorsorgeuntersuchung bearbeiten",
        stored.version,
    )
