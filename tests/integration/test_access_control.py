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
    web.login("brandt")
    assert web.client.get("/ohne-deklaration").status_code == 403


def test_medical_roles_cannot_open_system_status(web):
    """Direct calls with the wrong role are rejected (NFA-02)."""
    for username in ("keller", "weber"):
        web.login(username)
        response = web.client.get("/system")
        assert response.status_code == 403
        assert "Kein Zugriff" in response.get_data(as_text=True)
        web.post("/abmelden")


def test_administration_can_open_system_status(web):
    """The administration reaches the technical status page."""
    web.login("brandt")
    response = web.client.get("/system")
    assert response.status_code == 200
    assert "Systemstatus" in response.get_data(as_text=True)


def test_navigation_shows_only_permitted_areas(web):
    """The navigation hides areas the role may not access."""
    web.login("keller")
    assert "/system" not in web.client.get("/").get_data(as_text=True)
    web.post("/abmelden")
    web.login("brandt")
    assert "/system" in web.client.get("/").get_data(as_text=True)
