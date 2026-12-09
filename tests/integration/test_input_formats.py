"""Tests of the input aid for dates and times (Ä-31).

The script sets dots and colon while typing; its behaviour is checked
in the browser (docs/nachweise/eingabehilfe.md). These tests secure
that every date and time field of the dialogs carries the marker the
script looks for, so no field is forgotten.
"""

import re
from pathlib import Path

import praxisrecall.web
from tests.integration.test_record import DIABETES
from tests.integration.test_unsaved_warning import record_url

INPUT = re.compile(r"<input\b[^>]*>")
APP_SCRIPT = Path(praxisrecall.web.__file__).parent / "static/js/app.js"


def date_and_time_fields(page: str) -> list[tuple[str, str]]:
    """Return kind and tag of every date or time field of a page."""
    fields = []
    for tag in INPUT.findall(page):
        if 'type="hidden"' in tag:
            continue
        if 'placeholder="TT.MM.JJJJ"' in tag or 'name="datum"' in tag:
            fields.append(("date", tag))
        elif 'placeholder="HH:MM"' in tag:
            fields.append(("time", tag))
    return fields


def assert_marked(page: str) -> int:
    """Assert that every date and time field has its format marker."""
    fields = date_and_time_fields(page)
    for kind, tag in fields:
        assert f'data-format="{kind}"' in tag, tag
    return len(fields)


def test_every_date_and_time_field_is_marked(web, services):
    """Patient, record, appointment and office hours dialogs."""
    url = record_url(web, services)
    web.post(f"{url}/diagnosen/neu", DIABETES)
    patient_id = url.rsplit("/", 1)[1]
    pages = {
        "/patienten/neu": 1,
        f"{url}/stammdaten": 2,
        f"{url}/diagnosen": 1,
        f"{url}/diagnosen/neu": 1,
        f"{url}/medikation/neu": 2,
        f"{url}/vitalwerte/neu": 2,
        f"{url}/impfungen/neu": 1,
        f"{url}/vorsorge/neu": 1,
        f"/kalender/termin/neu?patient={patient_id}": 2,
        "/kalender/sprechzeiten": 2,
    }
    for path, expected in pages.items():
        response = web.client.get(path)
        assert response.status_code == 200, path
        page = response.get_data(as_text=True)
        assert assert_marked(page) >= expected, path


def test_search_field_is_left_alone(web):
    """The search takes names as well as dates and is not formatted."""
    web.login("sabine.keller")
    page = web.client.get("/patienten/").get_data(as_text=True)
    search = next(tag for tag in INPUT.findall(page) if 'name="q"' in tag)
    assert "data-format" not in search


def test_script_formats_marked_fields():
    """The script reacts to the marker of the templates."""
    script = APP_SCRIPT.read_text(encoding="utf-8")
    assert "input.dataset.format in FORMATS" in script
    assert "date:" in script
    assert "time:" in script
