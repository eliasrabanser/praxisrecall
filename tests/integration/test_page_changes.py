"""Tests of calm page changes (Ä-30, AE-34).

What the browser shows during a page change cannot be tested here; the
measurement in docs/nachweise/seitenwechsel.md covers it. These tests
secure the prerequisites: exactly one marker per page for the gliding
transitions, no transition with reduced motion and a reserved space for
the scroll bar.
"""

import re
from pathlib import Path

import praxisrecall.web
from tests.integration.test_unsaved_warning import record_url

STYLESHEET = Path(praxisrecall.web.__file__).parent / "static/css/app.css"


def test_active_navigation_entry_carries_the_marker(web):
    """Only the entry of the open area has the gold marker."""
    web.login("sabine.keller")
    page = web.client.get("/patienten/").get_data(as_text=True)
    assert page.count('class="nav-marker"') == 1
    active = re.search(r'<a class="nav-link is-active"[^>]*>(.*?)</a>', page)
    assert 'class="nav-marker"' in active[1]
    assert "Patient:innen" in active[1]


def test_open_register_of_a_record_carries_the_marker(web, services):
    """The underline marks the open register and glides to the next."""
    url = record_url(web, services)
    for path, label in ((url, "Übersicht"), (f"{url}/diagnosen", "Diagnosen")):
        page = web.client.get(path).get_data(as_text=True)
        tabs = page[page.index('<nav class="record-tabs"') :]
        assert page.count('class="record-tab-marker"') == 1
        current = re.search(r'aria-current="page">([^<]*)<span', tabs)
        assert current[1] == label


def test_page_transitions_respect_reduced_motion():
    """With reduced motion the page changes without any transition."""
    css = STYLESHEET.read_text(encoding="utf-8")
    opt_in = css.index("@view-transition")
    media = css.rindex("@media", 0, opt_in)
    assert css.count("@view-transition") == 1
    assert (
        css[media:opt_in]
        .strip()
        .startswith("@media (prefers-reduced-motion: no-preference)")
    )


def test_space_of_the_scroll_bar_is_reserved():
    """Short and long pages keep the same width (no sideways jump)."""
    css = STYLESHEET.read_text(encoding="utf-8")
    assert re.search(r"html \{\s*scrollbar-gutter: stable;", css)


def test_contrast_mode_shows_only_the_open_entry():
    """In Windows contrast modes only the markers draw a line."""
    css = STYLESHEET.read_text(encoding="utf-8")
    forced = css[css.index("@media (forced-colors: active)") :]
    rule = forced[: forced.index("}\n}") + 3]
    assert ".record-tabs a" in rule
    assert ".nav-link" in rule
    assert "border-color: Canvas;" in rule
