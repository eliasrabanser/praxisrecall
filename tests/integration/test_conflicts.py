"""Tests of the dialog after a rejected save (GR-08, specification 3.3)."""

import re
from html import unescape

from sqlalchemy import select

from praxisrecall.persistence.models import Patient
from tests.conftest import WebSession

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
    "phone": "0151 2345678",
    "email": "",
    "address": "",
    "emergency_contact": "",
}
CONFLICT = "zwischenzeitlich von einer anderen Person geändert"
#: Row of the comparison: field, current state, own input.
ROW = re.compile(
    r'<tr><th scope="row">(.*?)</th>'
    r'<td class="cell-text">(.*?)</td>'
    r'<td class="cell-text">(.*?)</td></tr>',
    re.S,
)
SAME = "Der aktuelle Stand stimmt mit den eigenen Eingaben überein."
ADDRESS = "Hauptstraße 1, 80331 München"


def comparison_of(response) -> str:
    """Return the comparison section of a page; it must be present."""
    page = response.get_data(as_text=True)
    assert CONFLICT in page
    assert 'class="conflict-compare"' in page
    return page.split('class="conflict-compare"', 1)[1].split("</section>")[0]


def comparison(response) -> list[tuple[str, str, str]]:
    """Return the rows of the comparison: field, current, own input."""
    rows = ROW.findall(comparison_of(response))
    return [tuple(unescape(cell) for cell in row) for row in rows]


def stored(services):
    """Load the stored patient."""
    with services.database.unit_of_work() as uow:
        return uow.session.scalar(select(Patient))


def sessions(app):
    """Log in a doctor and a medical assistant in two browsers."""
    doctor, assistant = (
        WebSession(app.test_client()),
        WebSession(app.test_client()),
    )
    doctor.login("sabine.keller")
    assistant.login("laura.weber")
    return doctor, assistant


def test_second_save_shows_current_state_and_own_input(app, services):
    """Both see the change of the other; nothing is lost (GR-08)."""
    doctor, assistant = sessions(app)
    doctor.post("/patienten/neu", ANNA)
    opened = stored(services)
    url = f"/patienten/{opened.id}/stammdaten/bearbeiten"
    form = {**ANNA, "version": str(opened.version)}
    saved = assistant.post(url, {**form, "phone": "0151 1111111"})
    assert saved.status_code == 302
    response = doctor.post(url, {**form, "address": ADDRESS})
    assert response.status_code == 200
    assert comparison(response) == [
        ("Adresse", "–", ADDRESS),
        ("Telefon", "0151 1111111", "0151 2345678"),
    ]
    page = response.get_data(as_text=True)
    current = stored(services)
    assert (current.phone, current.address) == ("0151 1111111", None)
    assert 'value="0151 1111111"' in page
    assert f'name="version" value="{current.version}"' in page
    assert "data-unsaved-warning data-unsaved>" in page
    adopted = doctor.post(
        url,
        {
            **ANNA,
            "phone": "0151 1111111",
            "address": ADDRESS,
            "version": str(current.version),
        },
    )
    assert adopted.status_code == 302
    final = stored(services)
    assert (final.phone, final.address) == ("0151 1111111", ADDRESS)


def test_same_change_of_both_needs_no_comparison(app, services):
    """If the input already matches the current state, no table appears."""
    doctor, assistant = sessions(app)
    doctor.post("/patienten/neu", ANNA)
    opened = stored(services)
    url = f"/patienten/{opened.id}/stammdaten/bearbeiten"
    form = {**ANNA, "phone": "0151 1111111", "version": str(opened.version)}
    assert assistant.post(url, form).status_code == 302
    response = doctor.post(url, form)
    section = comparison_of(response)
    assert SAME in section
    assert "<table" not in section
    assert comparison(response) == []
    page = response.get_data(as_text=True)
    assert "data-unsaved-warning>" in page


def test_forms_without_conflict_show_no_comparison(app, services):
    """Opening or correcting a form shows no comparison."""
    doctor, _ = sessions(app)
    doctor.post("/patienten/neu", ANNA)
    opened = stored(services)
    url = f"/patienten/{opened.id}/stammdaten/bearbeiten"
    page = doctor.client.get(url).get_data(as_text=True)
    assert "conflict-compare" not in page
    invalid = doctor.post(
        url, {**ANNA, "birth_date": "31.02.1968", "version": "1"}
    ).get_data(as_text=True)
    assert "conflict-compare" not in invalid
