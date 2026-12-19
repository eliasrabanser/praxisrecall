"""
Form helpers shared by the registers of the medical record (D05).

All kinds of entries use the generic form entry_form.html (AE-19); the
views only describe their fields.
"""

from flask import abort, flash, g, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from praxisrecall.domain.errors import NotFoundError
from praxisrecall.web.conflicts import differences
from praxisrecall.web.context import services


def form_version() -> int:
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


def submitted(fields) -> dict[str, str]:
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


def today_text() -> str:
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


def now_text() -> str:
    """
    Return the current local time as default for time fields (HH:MM).

    input arguments:
    - none
    dependencies:
    - RecordService.now_local
    output arguments:
    Current time as text (str)
    """
    return services().records.now_local().strftime("%H:%M")


def entry_form(
    patient_id,
    view,
    title,
    fields,
    values,
    errors,
    cancel,
    template="entry_form.html",
    own_input=None,
    **extra,
):
    """
    Render the generic form of dialog D05 for one kind of entry.

    input arguments:
    - patient_id: primary key of the patient
    - view: action naming the register of the form (Ä-14)
    - title: heading of the form
    - fields: descriptions of the form fields (list of dict)
    - values: values per field
    - errors: German message per invalid field
    - cancel: address of the register to return to
    - template: template that extends entry_form.html, e.g. with an
      introduction above the fields
    - own_input: values per field of a save that was rejected because
      another person changed the entry in the meantime (GR-08), or
      None; values then hold the current state
    - extra: version, error message and further values of the template
    dependencies:
    - RecordService.header (records the access, NFA-03), differences
    output arguments:
    The rendered form (HTML); after a rejected save with the fields in
    which the current state differs from the own input
    (specification 3.3)
    """
    try:
        header = services().records.header(g.user.id, patient_id, view)
    except NotFoundError:
        abort(404)
    return render_template(
        template,
        record=header,
        title=title,
        fields=fields,
        values=values,
        errors=errors,
        cancel=cancel,
        conflict=None
        if own_input is None
        else differences(fields, values, own_input),
        **extra,
    )


def confirm(register: str, patient_id: int, message: str) -> Response:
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


def rejected(register: str, patient_id: int, failure) -> Response:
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
