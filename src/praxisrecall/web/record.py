"""
Registers of the medical record: diagnoses, allergies and medication.

Doctors read and write all entries; medical assistants read them only
(requirements document, table 7). Entries are never deleted, but
closed, lifted or discontinued (GR-06).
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

from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.permissions import Permission
from praxisrecall.domain.record import DiagnosisKind
from praxisrecall.web.access import requires
from praxisrecall.web.context import services

bp = Blueprint("record", __name__, url_prefix="/patienten/<int:patient_id>")

DIAGNOSIS_FIELDS = ("icd10_code", "designation", "kind", "diagnosed_on")
MEDICATION_FIELDS = (
    "substance",
    "dosage",
    "schedule",
    "start_date",
    "end_date",
    "prescribed_by",
    "external_source",
)


def _version() -> int:
    """
    Read the version field of the submitted form (GR-08).

    input arguments:
    - none (form field version)
    dependencies:
    - none
    output arguments:
    Version (int), -1 if invalid
    """
    value = request.form.get("version", "")
    return int(value) if value.isdigit() else -1


def _submitted(fields) -> dict[str, str]:
    """
    Read the submitted values of a form.

    input arguments:
    - fields: names of the form fields
    dependencies:
    - none
    output arguments:
    Values per field (dict)
    """
    return {field: request.form.get(field, "") for field in fields}


def _today_text() -> str:
    """
    Return today as default for date fields (TT.MM.JJJJ).

    input arguments:
    - none
    dependencies:
    - RecordService.today
    output arguments:
    Today's date as text (str)
    """
    return services().records.today().strftime("%d.%m.%Y")


def _register(view: str, method: str, patient_id: int, action_errors=None):
    """
    Render a register of the record.

    input arguments:
    - view: name of the template
    - method: name of the RecordService method that opens the register
    - patient_id: primary key of the patient
    - action_errors: German message per entry action, or None
    dependencies:
    - RecordService (records the access, NFA-03)
    output arguments:
    The rendered register (HTML)
    """
    try:
        register = getattr(services().records, method)(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        view,
        record=register.header,
        register=register,
        action_errors=action_errors or {},
        today=_today_text(),
    )


def _entry_form(patient_id, title, fields, values, errors, cancel, **extra):
    """
    Render the generic form of dialog D05 for one kind of entry.

    input arguments:
    - patient_id: primary key of the patient
    - title: heading of the form
    - fields: descriptions of the form fields (list of dict)
    - values: values per field
    - errors: German message per invalid field
    - cancel: address of the register to return to
    - extra: version and error message, if any
    dependencies:
    - RecordService.header (records the access, NFA-03)
    output arguments:
    The rendered form (HTML)
    """
    try:
        header = services().records.header(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    return render_template(
        "entry_form.html",
        record=header,
        title=title,
        fields=fields,
        values=values,
        errors=errors,
        cancel=cancel,
        **extra,
    )


def _after_change(register: str, patient_id: int, message: str) -> Response:
    """
    Confirm a change and return to the register.

    input arguments:
    - register: endpoint of the register
    - patient_id: primary key of the patient
    - message: German confirmation
    dependencies:
    - none
    output arguments:
    Redirect to the register
    """
    flash(message, "info")
    return redirect(url_for(register, patient_id=patient_id))


def _rejected(register: str, patient_id: int, failure) -> Response:
    """
    Report a conflict and return to the register.

    input arguments:
    - register: endpoint of the register
    - patient_id: primary key of the patient
    - failure: ConflictError or ConcurrentModificationError
    dependencies:
    - none
    output arguments:
    Redirect to the register
    """
    flash(failure.message, "error")
    return redirect(url_for(register, patient_id=patient_id))


# ----- diagnoses (US-06) ------------------------------------------------


def _diagnosis_fields() -> list[dict]:
    """
    Describe the fields of a diagnosis (table 6).

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Field descriptions (list of dict)
    """
    return [
        {
            "name": "icd10_code",
            "label": "ICD-10-Code",
            "maxlength": 6,
            "hint": "z. B. E11 oder E11.9",
        },
        {"name": "designation", "label": "Bezeichnung"},
        {
            "name": "kind",
            "label": "Art",
            "options": [(kind.value, kind.label) for kind in DiagnosisKind],
        },
        {
            "name": "diagnosed_on",
            "label": "Festgestellt am",
            "date": True,
        },
    ]


@bp.get("/diagnosen")
@requires(Permission.MEDICAL_READ)
def diagnoses(patient_id: int) -> str:
    """
    Show open and closed diagnoses (US-06).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register("record_diagnoses.html", "diagnoses", patient_id)


@bp.route("/diagnosen/neu", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def diagnosis_new(patient_id: int) -> str | Response:
    """
    Document a diagnosis (D05, US-06).

    input arguments:
    - patient_id: primary key of the patient (form fields of the
      diagnosis)
    dependencies:
    - RecordService.create_diagnosis
    output arguments:
    The form, or a redirect to the register after saving
    """
    values = {"diagnosed_on": _today_text()}
    errors = {}
    if request.method == "POST":
        values = _submitted(DIAGNOSIS_FIELDS)
        try:
            services().records.create_diagnosis(g.user.id, patient_id, values)
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            return _after_change(
                "record.diagnoses",
                patient_id,
                "Die Diagnose wurde gespeichert.",
            )
    return _entry_form(
        patient_id,
        "Diagnose hinzufügen",
        _diagnosis_fields(),
        values,
        errors,
        url_for("record.diagnoses", patient_id=patient_id),
    )


@bp.route("/diagnosen/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def diagnosis_edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct a diagnosis (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the diagnosis (form fields and version)
    dependencies:
    - RecordService.update_diagnosis
    output arguments:
    The form, or a redirect to the register after saving
    """
    records = services().records
    try:
        stored = records.diagnosis(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    values = {
        "icd10_code": stored.icd10_code,
        "designation": stored.designation,
        "kind": stored.kind.value,
        "diagnosed_on": stored.diagnosed_on.strftime("%d.%m.%Y"),
    }
    errors, error, version = {}, None, stored.version
    if request.method == "POST":
        submitted = _submitted(DIAGNOSIS_FIELDS)
        try:
            records.update_diagnosis(
                g.user.id, patient_id, entry_id, _version(), submitted
            )
        except ValidationError as failure:
            values, errors = submitted, failure.field_errors
            version = request.form.get("version", "")
        except ConcurrentModificationError as failure:
            error = failure.message
        else:
            return _after_change(
                "record.diagnoses",
                patient_id,
                "Die Diagnose wurde gespeichert.",
            )
    return _entry_form(
        patient_id,
        "Diagnose bearbeiten",
        _diagnosis_fields(),
        values,
        errors,
        url_for("record.diagnoses", patient_id=patient_id),
        version=version,
        error=error,
    )


@bp.post("/diagnosen/<int:entry_id>/abschliessen")
@requires(Permission.MEDICAL_WRITE)
def diagnosis_close(patient_id: int, entry_id: int) -> str | Response:
    """
    Mark a diagnosis as closed (US-06, GR-09).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the diagnosis (form fields datum, version)
    dependencies:
    - RecordService.close_diagnosis
    output arguments:
    The register with a message, or a redirect to it
    """
    try:
        services().records.close_diagnosis(
            g.user.id,
            patient_id,
            entry_id,
            _version(),
            request.form.get("datum", ""),
        )
    except NotFoundError:
        abort(404)
    except ValidationError as failure:
        return _register(
            "record_diagnoses.html",
            "diagnoses",
            patient_id,
            failure.field_errors,
        )
    except (ConflictError, ConcurrentModificationError) as failure:
        return _rejected("record.diagnoses", patient_id, failure)
    return _after_change(
        "record.diagnoses", patient_id, "Die Diagnose wurde abgeschlossen."
    )


# ----- allergies (US-07) ------------------------------------------------


@bp.get("/allergien")
@requires(Permission.MEDICAL_READ)
def allergies(patient_id: int) -> str:
    """
    Show active and lifted allergies (US-07).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register("record_allergies.html", "allergies", patient_id)


@bp.post("/allergien")
@requires(Permission.MEDICAL_WRITE)
def allergy_new(patient_id: int) -> str | Response:
    """
    Record an allergy or intolerance (US-07, GR-34).

    input arguments:
    - patient_id: primary key of the patient (form fields trigger,
      reaction)
    dependencies:
    - RecordService.create_allergy
    output arguments:
    The register with messages, or a redirect to it
    """
    try:
        services().records.create_allergy(
            g.user.id,
            patient_id,
            request.form.get("trigger", ""),
            request.form.get("reaction", ""),
        )
    except NotFoundError:
        abort(404)
    except ValidationError as failure:
        return _register(
            "record_allergies.html",
            "allergies",
            patient_id,
            failure.field_errors,
        )
    return _after_change(
        "record.allergies", patient_id, "Die Allergie wurde gespeichert."
    )


@bp.post("/allergien/keine-bekannt")
@requires(Permission.MEDICAL_WRITE)
def allergy_none_known(patient_id: int) -> Response:
    """
    Document that no allergies are known (US-07, GR-34).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - RecordService.record_no_known_allergies
    output arguments:
    Redirect to the register
    """
    try:
        services().records.record_no_known_allergies(g.user.id, patient_id)
    except NotFoundError:
        abort(404)
    except ConflictError as failure:
        return _rejected("record.allergies", patient_id, failure)
    return _after_change(
        "record.allergies", patient_id, "„Keine bekannt“ wurde dokumentiert."
    )


@bp.post("/allergien/<int:entry_id>/aufheben")
@requires(Permission.MEDICAL_WRITE)
def allergy_lift(patient_id: int, entry_id: int) -> str | Response:
    """
    Lift an allergy entry with a date (US-07, GR-34).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the allergy (form fields datum, version)
    dependencies:
    - RecordService.lift_allergy
    output arguments:
    The register with a message, or a redirect to it
    """
    try:
        services().records.lift_allergy(
            g.user.id,
            patient_id,
            entry_id,
            _version(),
            request.form.get("datum", ""),
        )
    except NotFoundError:
        abort(404)
    except ValidationError as failure:
        return _register(
            "record_allergies.html",
            "allergies",
            patient_id,
            failure.field_errors,
        )
    except (ConflictError, ConcurrentModificationError) as failure:
        return _rejected("record.allergies", patient_id, failure)
    return _after_change(
        "record.allergies", patient_id, "Der Eintrag wurde aufgehoben."
    )


# ----- medication (US-08) -----------------------------------------------


def _medication_fields() -> list[dict]:
    """
    Describe the fields of a medication (table 6, GR-32).

    input arguments:
    - none
    dependencies:
    - RecordService.doctors
    output arguments:
    Field descriptions (list of dict)
    """
    doctors = [(str(key), name) for key, name in services().records.doctors()]
    return [
        {"name": "substance", "label": "Wirkstoff"},
        {"name": "dosage", "label": "Dosierung", "hint": "z. B. 1000 mg"},
        {
            "name": "schedule",
            "label": "Einnahmeschema",
            "hint": "z. B. 1-0-1",
        },
        {"name": "start_date", "label": "Startdatum", "date": True},
        {
            "name": "end_date",
            "label": "Enddatum",
            "date": True,
            "required": False,
        },
        {
            "name": "prescribed_by",
            "label": "Verordnet von",
            "options": doctors,
            "required": False,
            "empty": "externe Stelle (unten angeben)",
        },
        {
            "name": "external_source",
            "label": "Externe Stelle",
            "required": False,
            "maxlength": 100,
            "hint": "nur bei Verordnung außerhalb der Praxis",
        },
    ]


@bp.get("/medikation")
@requires(Permission.MEDICAL_READ)
def medications(patient_id: int) -> str:
    """
    Show current and discontinued medication (US-08).

    input arguments:
    - patient_id: primary key of the patient
    dependencies:
    - _register
    output arguments:
    The rendered register (HTML)
    """
    return _register("record_medications.html", "medications", patient_id)


@bp.route("/medikation/neu", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def medication_new(patient_id: int) -> str | Response:
    """
    Record a medication (D05, US-08).

    input arguments:
    - patient_id: primary key of the patient (form fields of the
      medication)
    dependencies:
    - RecordService.create_medication
    output arguments:
    The form, or a redirect to the register after saving
    """
    values = {"start_date": _today_text(), "prescribed_by": str(g.user.id)}
    errors = {}
    if request.method == "POST":
        values = _submitted(MEDICATION_FIELDS)
        try:
            services().records.create_medication(g.user.id, patient_id, values)
        except NotFoundError:
            abort(404)
        except ValidationError as failure:
            errors = failure.field_errors
        else:
            return _after_change(
                "record.medications",
                patient_id,
                "Die Medikation wurde gespeichert.",
            )
    return _entry_form(
        patient_id,
        "Medikation hinzufügen",
        _medication_fields(),
        values,
        errors,
        url_for("record.medications", patient_id=patient_id),
    )


@bp.route("/medikation/<int:entry_id>", methods=["GET", "POST"])
@requires(Permission.MEDICAL_WRITE)
def medication_edit(patient_id: int, entry_id: int) -> str | Response:
    """
    Correct a medication (D05, GR-07, GR-08).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the medication (form fields and version)
    dependencies:
    - RecordService.update_medication
    output arguments:
    The form, or a redirect to the register after saving
    """
    records = services().records
    try:
        stored = records.medication(patient_id, entry_id)
    except NotFoundError:
        abort(404)
    values = {
        "substance": stored.substance,
        "dosage": stored.dosage,
        "schedule": stored.schedule,
        "start_date": stored.start_date.strftime("%d.%m.%Y"),
        "end_date": stored.end_date.strftime("%d.%m.%Y")
        if stored.end_date
        else "",
        "prescribed_by": str(stored.prescribed_by_id or ""),
        "external_source": stored.external_source or "",
    }
    errors, error, version = {}, None, stored.version
    if request.method == "POST":
        submitted = _submitted(MEDICATION_FIELDS)
        try:
            records.update_medication(
                g.user.id, patient_id, entry_id, _version(), submitted
            )
        except ValidationError as failure:
            values, errors = submitted, failure.field_errors
            version = request.form.get("version", "")
        except ConcurrentModificationError as failure:
            error = failure.message
        else:
            return _after_change(
                "record.medications",
                patient_id,
                "Die Medikation wurde gespeichert.",
            )
    return _entry_form(
        patient_id,
        "Medikation bearbeiten",
        _medication_fields(),
        values,
        errors,
        url_for("record.medications", patient_id=patient_id),
        version=version,
        error=error,
    )


@bp.post("/medikation/<int:entry_id>/absetzen")
@requires(Permission.MEDICAL_WRITE)
def medication_discontinue(patient_id: int, entry_id: int) -> Response:
    """
    Discontinue a medication; the end date becomes today (GR-10).

    input arguments:
    - patient_id: primary key of the patient
    - entry_id: primary key of the medication (form field version)
    dependencies:
    - RecordService.discontinue_medication
    output arguments:
    Redirect to the register
    """
    try:
        services().records.discontinue_medication(
            g.user.id, patient_id, entry_id, _version()
        )
    except NotFoundError:
        abort(404)
    except (ConflictError, ConcurrentModificationError) as failure:
        return _rejected("record.medications", patient_id, failure)
    return _after_change(
        "record.medications", patient_id, "Die Medikation wurde abgesetzt."
    )
