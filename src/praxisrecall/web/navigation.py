"""
Navigation of the sidebar (specification, section 6.1).

The navigation shows only the areas the role of the logged-in person
may access; the server checks every request independently of it.
"""

from dataclasses import dataclass

from flask import Flask, g

from praxisrecall.domain.accounts import SessionUser
from praxisrecall.domain.permissions import Permission, has_permission
from praxisrecall.domain.roles import Role


@dataclass(frozen=True)
class NavItem:
    """
    Entry of the navigation.

    attributes:
    - label: German name of the area
    - endpoint: Flask endpoint of the area
    - permission: required permission, or None for every person
    """

    label: str
    endpoint: str
    permission: Permission | None = None


def navigation_for(user: SessionUser | None) -> list[NavItem]:
    """
    Compose the navigation for the logged-in person.

    input arguments:
    - user: logged-in person, or None
    dependencies:
    - has_permission
    output arguments:
    Entries the role may access, in display order (list)
    """
    if user is None:
        return []
    start = "Verwaltung" if user.role is Role.ADMINISTRATION else "Heute"
    items = [
        NavItem(start, "main.index"),
        NavItem(
            "Systemstatus", "main.system_status", Permission.SYSTEM_STATUS
        ),
    ]
    return [
        item
        for item in items
        if item.permission is None
        or has_permission(user.role, item.permission)
    ]


def register_navigation(app: Flask) -> None:
    """
    Provide the navigation to all templates.

    input arguments:
    - app: Flask application
    dependencies:
    - navigation_for
    output arguments:
    none
    """

    @app.context_processor
    def inject_navigation() -> dict:
        """Add the navigation of the logged-in person to the context."""
        return {"navigation": navigation_for(g.get("user"))}
