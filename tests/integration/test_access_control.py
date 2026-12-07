"""Tests of the access control (NFA-02, specification section 6.1)."""

from praxisrecall.web.access import declared_access


def test_every_view_declares_its_access(app):
    """No view exists without access declaration (secure by default)."""
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        view = app.view_functions[rule.endpoint]
        assert declared_access(view) is not None, rule.rule


def test_view_without_declaration_is_rejected(app, web):
    """A forgotten declaration closes the view instead of opening it."""
    app.add_url_rule("/ohne-deklaration", "undeclared", lambda: "offen")
    web.login("thomas.brandt")
    assert web.client.get("/ohne-deklaration").status_code == 403


def test_medical_roles_cannot_open_system_status(web):
    """Direct calls with the wrong role are rejected (NFA-02)."""
    for username in ("sabine.keller", "laura.weber"):
        web.login(username)
        response = web.client.get("/system")
        assert response.status_code == 403
        assert "Kein Zugriff" in response.get_data(as_text=True)
        web.post("/abmelden")


def test_administration_can_open_system_status(web):
    """The administration reaches the technical status page."""
    web.login("thomas.brandt")
    response = web.client.get("/system")
    assert response.status_code == 200
    assert "Systemstatus" in response.get_data(as_text=True)


def test_navigation_shows_only_permitted_areas(web):
    """The navigation hides areas the role may not access."""
    web.login("sabine.keller")
    assert "/system" not in web.client.get("/").get_data(as_text=True)
    web.post("/abmelden")
    web.login("thomas.brandt")
    assert "/system" in web.client.get("/").get_data(as_text=True)


def test_administration_navigation_lists_its_areas(web):
    """The administration reaches all its dialogs via the navigation."""
    web.login("thomas.brandt")
    page = web.client.get("/").get_data(as_text=True)
    for link in (
        "/verwaltung/benutzer",
        "/verwaltung/zugriffsprotokoll",
        "/verwaltung/datensicherung",
    ):
        assert f'href="{link}"' in page


def test_navigation_marks_the_current_area(web):
    """Subpages of an area highlight the area in the navigation."""
    web.login("thomas.brandt")
    page = web.client.get("/verwaltung/benutzer/neu").get_data(as_text=True)
    assert 'href="/verwaltung/benutzer" aria-current="page"' in page
