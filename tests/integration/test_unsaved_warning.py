"""Tests of the warning before unsaved changes are discarded (AE-20)."""

from sqlalchemy import select

from praxisrecall.persistence.models import Patient

ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}


def record_url(web, services):
    """Create a patient as doctor and return the record address."""
    web.login("sabine.keller")
    web.post("/patienten/neu", ANNA)
    with services.database.unit_of_work() as uow:
        patient_id = uow.session.scalar(select(Patient.id))
    return f"/patienten/{patient_id}"


def test_pages_load_script_and_dialog(web, services):
    """Every page loads the script and holds the dialog."""
    url = record_url(web, services)
    page = web.client.get(url).get_data(as_text=True)
    assert 'src="/static/js/app.js?v=' in page
    assert 'id="ungespeichert"' in page
    assert "Änderungen verwerfen" in page


def test_script_is_served_under_the_security_policy(client):
    """The script comes from the application itself (script-src 'self')."""
    response = client.get("/static/js/app.js")
    assert response.status_code == 200
    assert "javascript" in response.content_type


def test_entry_forms_are_watched(web, services):
    """Input forms are marked for the warning."""
    url = record_url(web, services)
    for target in (
        "/diagnosen/neu",
        "/medikation/neu",
        "/stammdaten/bearbeiten",
    ):
        page = web.client.get(url + target).get_data(as_text=True)
        assert "data-unsaved-warning" in page
        assert "data-unsaved " not in page and "data-unsaved>" not in page


def test_rejected_entries_count_as_unsaved(web, services):
    """After a validation error the form is unsaved from the start."""
    url = record_url(web, services)
    page = web.post(
        f"{url}/diagnosen/neu",
        {
            "icd10_code": "E1",
            "designation": "Test",
            "kind": "acute",
            "diagnosed_on": "01.12.2026",
        },
    ).get_data(as_text=True)
    assert "data-unsaved-warning data-unsaved>" in page
