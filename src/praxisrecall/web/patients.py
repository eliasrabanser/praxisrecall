"""
Patient dialogs: search (D03), record (D04), master data (D05, D10).

Doctors and medical assistants may use all of them; the administration
has no access to patient data (requirements document, table 7).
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

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.patients import (
    ContactChannel,
    InsuranceType,
    PatientInput,
    Sex,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.services.patient_service import (
    PatientView,
    PossibleDuplicateError,
)
from praxisrecall.services.record_history import FIELD_LABELS
from praxisrecall.web.access import requires
from praxisrecall.web.conflicts import differences
from praxisrecall.web.context import services

bp = Blueprint("patients", __name__, url_prefix="/patienten")

#: Form fields of the master data in the order of the form.
FIELDS = (
    "first_name",
    "last_name",
    "birth_date",
    "sex",
    "insurance_type",
    "insurance_number",
    "address",
    "phone",
    "email",
    "emergency_contact",
)


def _options(enum_type) -> list[tuple[str, str]]:
    """
    List the values of an enumeration for a selection field.

    input arguments:
    - enum_type: enumeration with German labels
    dependencies:
    - none
    output arguments:
    Pairs of stored value and German label (list)
    """
    return [(member.value, member.label) for member in enum_type]


def _form_from_request() -> dict[str, str]:
    """
    Read the master data fields of the submitted form.

    input arguments:
    - none (form of the current request)
    dependencies:
    - FIELDS
    output arguments:
    Submitted values per field (dict)
    """
    return {field: request.form.get(field, "") for field in FIELDS}


def _form_of(patient: PatientView) -> dict[str, str]:
    """
    Fill the master data form with stored values.

    input arguments:
    - patient: record view
    dependencies:
    - none
    output arguments:
    Values per field (dict)
    """
    return {
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "birth_date": patient.birth_date.strftime("%d.%m.%Y"),
        "sex": patient.sex.value,
        "insurance_type": patient.insurance_type.value,
        "insurance_number": patient.insurance_number,
        "address": patient.address or "",
        "phone": patient.phone or "",
        "email": patient.email or "",
        "emergency_contact": patient.emergency_contact or "",
    }


def _compared_fields() -> list[dict]:
    """
    Describe the master data fields for the comparison after a conflict.

    input arguments:
    - none
    dependencies:
    - FIELD_LABELS of the change history, _options
    output arguments:
    Field descriptions with name, label and the options of the
    selection fields (list of dict)
    """
    options = {"sex": _options(Sex), "insurance_type": _options(InsuranceType)}
    return [
        {"name": name, "label": label, "options": options.get(name)}
        for name, label in FIELD_LABELS["patient"].items()
    ]


def _render_form(form, errors=None, **context) -> str:
    """
    Render the master data form for creating or editing.

    input arguments:
    - form: values per field
    - errors: German message per invalid field
    - context: further template values (patient, duplicates, error,
      conflict)
    dependencies:
    - template patient_form.html
    output arguments:
    The rendered page (HTML)
    """
    return render_template(
        "patient_form.html",
        form=form,
        errors=errors or {},
        sexes=_options(Sex),
        insurance_types=_options(InsuranceType),
        **context,
    )


def _open_record(patient_id: int) -> PatientView:
    """
    Load a record for the current person or answer "not found".

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - PatientService.patient (records the access, NFA-03)
    output arguments:
    Record view; aborts with HTTP 404
    """
    try:
        return services().patients.patient(g.user.id, patient_id)
    except NotFoundError:
        abort(404)


@bp.get("/")
@requires(Permission.PATIENT_READ)
def search() -> str:
    """
    List persons alphabetically or search them (D03, US-04, Ä-12).

    input arguments:
    - none (query parameters q for the search term, seite for the page)
    dependencies:
    - PatientService.find
    output arguments:
    The rendered list (HTML)
    """
    term = request.args.get("q", "").strip()
    page = request.args.get("seite", "1")
    result = services().patients.find(term, int(page) if page.isdigit() else 1)
    return render_template("patients.html", term=term, result=result)


@bp.route("/neu", methods=["GET", "POST"])
@requires(Permission.PATIENT_WRITE)
def create() -> str | Response:
    """
    Create a patient with master data (D10, US-02, GR-04).

    input arguments:
    - none (form fields of the master data, dublette_bestaetigt)
    dependencies:
    - PatientService.create
    output arguments:
    The form, or a redirect to the new record
    """
    if request.method == "GET":
        return _render_form({field: "" for field in FIELDS}, creating=True)
    form = _form_from_request()
    try:
        patient_id = services().patients.create(
            g.user.id,
            PatientInput(**form),
            confirm_duplicate=request.form.get("dublette_bestaetigt") == "1",
        )
    except ValidationError as failure:
        return _render_form(form, failure.field_errors, creating=True)
    except PossibleDuplicateError as warning:
        return _render_form(form, creating=True, duplicates=warning.matches)
    flash("Die Patientin bzw. der Patient wurde angelegt.", "info")
    return redirect(url_for("patients.record", patient_id=patient_id))


@bp.get("/<int:patient_id>")
@requires(Permission.PATIENT_READ)
def record(patient_id: int) -> str:
    """
    Show the overview of the record (D04, US-05).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - RecordService.overview (records the access, NFA-03)
    output arguments:
    The rendered overview (HTML)
    """
    try:
        overview = services().records.overview(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "record_overview.html", record=overview.header, overview=overview
    )


def _master_data_page(patient_id: int, consent_errors=None) -> str:
    """
    Render the register with master data and consents.

    input arguments:
    - patient_id: primary key of the patient
    - consent_errors: German message per consent form, or None
    dependencies:
    - RecordService.header (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        header = services().records.header(
            g.user.id, patient_id, AccessAction.VIEWED_MASTER_DATA
        )
    except NotFoundError:
        abort(404)
    return render_template(
        "patient.html",
        record=header,
        patient=header.patient,
        today=services().patients.today(),
        consent_errors=consent_errors or {},
    )


@bp.get("/<int:patient_id>/stammdaten")
@requires(Permission.PATIENT_READ)
def master_data(patient_id: int) -> str:
    """
    Show master data and consents of a record (D04, US-03).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _master_data_page
    output arguments:
    The rendered register (HTML)
    """
    return _master_data_page(patient_id)


@bp.route("/<int:patient_id>/stammdaten/bearbeiten", methods=["GET", "POST"])
@requires(Permission.PATIENT_WRITE)
def edit(patient_id: int) -> str | Response:
    """
    Change the master data of a patient (D05, US-03, GR-08).

    input arguments:
    - patient_id: primary key of the patient (form fields of the
      master data and version)
    dependencies:
    - PatientService.update
    output arguments:
    The form, or a redirect to the record after saving
    """
    patient = _open_record(patient_id)
    if request.method == "GET":
        return _render_form(
            _form_of(patient), patient=patient, version=patient.version
        )
    form = _form_from_request()
    version = request.form.get("version", "")
    try:
        services().patients.update(
            g.user.id,
            patient_id,
            int(version) if version.isdigit() else -1,
            PatientInput(**form),
        )
    except ValidationError as failure:
        return _render_form(
            form, failure.field_errors, patient=patient, version=version
        )
    except ConcurrentModificationError as failure:
        current = _form_of(patient)
        return _render_form(
            current,
            patient=patient,
            version=patient.version,
            error=failure.message,
            conflict=differences(_compared_fields(), current, form),
        )
    flash("Die Stammdaten wurden gespeichert.", "info")
    return redirect(url_for("patients.master_data", patient_id=patient_id))


@bp.post("/<int:patient_id>/einwilligungen")
@requires(Permission.PATIENT_WRITE)
def consent(patient_id: int) -> str | Response:
    """
    Record or revoke a consent to be contacted (US-03).

    input arguments:
    - patient_id: primary key of the patient (form fields kanal,
      aktion "erteilen" or "widerrufen", datum)
    dependencies:
    - PatientService.grant_consent, PatientService.revoke_consent
    output arguments:
    The record with messages, or a redirect to it after saving
    """
    try:
        channel = ContactChannel(request.form.get("kanal", ""))
    except ValueError:
        abort(400)
    patients = services().patients
    change = (
        patients.grant_consent
        if request.form.get("aktion") == "erteilen"
        else patients.revoke_consent
    )
    try:
        change(g.user.id, patient_id, channel, request.form.get("datum", ""))
    except NotFoundError:
        abort(404)
    except ValidationError as failure:
        return _master_data_page(patient_id, failure.field_errors)
    except ConflictError as failure:
        flash(failure.message, "error")
    else:
        flash("Die Einwilligung wurde gespeichert.", "info")
    return redirect(url_for("patients.master_data", patient_id=patient_id))


@bp.post("/<int:patient_id>/export")
@requires(Permission.RECORD_EXPORT)
def export(patient_id: int) -> Response:
    """
    Download the record as JSON file (US-20, specification chapter 5).

    The export is triggered by a form with CSRF token, so that no
    foreign link can start it, and is never cached by the browser.

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - ExportService.export (records the export, US-20 AK 3)
    output arguments:
    The file "praxisrecall_export_<ID>_<JJJJMMTT>.json" as download
    """
    try:
        exported = services().export.export(
            g.user.id, g.user.username, patient_id
        )
    except NotFoundError:
        abort(404)
    return Response(
        exported.content,
        mimetype="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{exported.filename}"'
            ),
            "Cache-Control": "no-store",
        },
    )
