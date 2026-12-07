"""
Navigation of the sidebar (specification, section 6.1).

The navigation shows only the areas the role of the logged-in person
may access; the server checks every request independently of it. The
area "Fälligkeiten" carries the number of overdue hints (GR-28).
"""

from dataclasses import dataclass

from flask import Flask, g

from praxisrecall.domain.accounts import SessionUser
from praxisrecall.domain.permissions import Permission, has_permission
from praxisrecall.web.context import services

#: Endpoints of the patient search and of all registers of a record.
RECORD_PREFIXES = (
    "patients.",
    "record.",
    "vitals.",
    "measures.",
    "history.",
    "appointments.",
)


@dataclass(frozen=True)
class NavItem:
    """
    Entry of the navigation.

    attributes:
    - label: German name of the area
    - endpoint: Flask endpoint of the area
    - permission: required permission, or None for every person
    - prefix: endpoints starting with it (or with one of several
      prefixes) belong to the area, or None
    """

    label: str
    endpoint: str
    permission: Permission | None = None
    prefix: str | tuple[str, ...] | None = None

    def matches(self, endpoint: str | None) -> bool:
        """
        Check whether a requested endpoint belongs to this area.

        input arguments:
        - endpoint: endpoint of the current request, or None
        dependencies:
        - none
        output arguments:
        True if the area is the current one
        """
        if endpoint is None:
            return False
        if endpoint == self.endpoint:
            return True
        return self.prefix is not None and endpoint.startswith(self.prefix)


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
    items = [
        NavItem("Heute", "main.index"),
        NavItem(
            "Patient:innen",
            "patients.search",
            Permission.PATIENT_READ,
            prefix=RECORD_PREFIXES,
        ),
        NavItem(
            "Kalender",
            "calendar.view",
            Permission.CALENDAR_READ,
            prefix="calendar.",
        ),
        NavItem(
            "Fälligkeiten", "due.overview", Permission.DUE_LIST, prefix="due."
        ),
        NavItem(
            "Benutzer",
            "admin.users",
            Permission.USER_ADMINISTRATION,
            prefix="admin.user",
        ),
        NavItem(
            "Recall-Regeln",
            "rules.overview",
            Permission.RULE_ADMINISTRATION,
            prefix="rules.",
        ),
        NavItem(
            "Zugriffsprotokoll", "admin.access_log", Permission.ACCESS_LOG_READ
        ),
        NavItem(
            "Datensicherung",
            "backup.overview",
            Permission.BACKUP,
            prefix="backup.",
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
    - navigation_for, RecallService.overdue_count
    output arguments:
    none
    """

    @app.context_processor
    def inject_navigation() -> dict:
        """Add the navigation and the overdue hints (GR-28) to the context."""
        user = g.get("user")
        overdue = (
            services().recall.overdue_count()
            if user is not None
            and has_permission(user.role, Permission.DUE_LIST)
            else 0
        )
        return {"navigation": navigation_for(user), "overdue_count": overdue}
