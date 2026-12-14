"""
Navigation of the sidebar (specification, section 6.1).

The navigation shows only the areas the role of the logged-in person
may access; the server checks every request independently of it. The
area "Fälligkeiten" carries the number of overdue hints (GR-28). Below
the areas, Ärzt:innen and MFA find the records they opened last, the
administration the rules and accounts it changed last (Ä-33, AE-35).
Every area has a key as in the mock-ups; a single key press opens it
unless the person switched the shortcuts off (Ä-05, AE-38).
"""

from dataclasses import dataclass

from flask import Flask, g, url_for

from praxisrecall.domain.accounts import SessionUser
from praxisrecall.domain.permissions import Permission, has_permission
from praxisrecall.services.recent_service import (
    ENTITY_ACCOUNT,
    ENTITY_RULE,
)
from praxisrecall.web.context import services
from praxisrecall.web.filters import format_date

#: Titles of the list below the areas (Ä-33).
RECENT_RECORDS = "Zuletzt geöffnet"
RECENT_CHANGES = "Zuletzt bearbeitet"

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
    - key: capital letter of the keyboard shortcut (Ä-05)
    - permission: required permission, or None for every person
    - prefix: endpoints starting with it (or with one of several
      prefixes) belong to the area, or None
    """

    label: str
    endpoint: str
    key: str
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
        NavItem("Heute", "main.index", "H"),
        NavItem(
            "Patient:innen",
            "patients.search",
            "P",
            Permission.PATIENT_READ,
            prefix=RECORD_PREFIXES,
        ),
        NavItem(
            "Kalender",
            "calendar.view",
            "K",
            Permission.CALENDAR_READ,
            prefix="calendar.",
        ),
        NavItem(
            "Fälligkeiten",
            "due.overview",
            "F",
            Permission.DUE_LIST,
            prefix="due.",
        ),
        NavItem(
            "Benutzer",
            "admin.users",
            "B",
            Permission.USER_ADMINISTRATION,
            prefix="admin.user",
        ),
        NavItem(
            "Recall-Regeln",
            "rules.overview",
            "R",
            Permission.RULE_ADMINISTRATION,
            prefix="rules.",
        ),
        NavItem(
            "Zugriffsprotokoll",
            "admin.access_log",
            "Z",
            Permission.ACCESS_LOG_READ,
        ),
        NavItem(
            "Datensicherung",
            "backup.overview",
            "D",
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


@dataclass(frozen=True)
class RecentLink:
    """
    Entry of the list below the areas of the navigation (Ä-33).

    attributes:
    - label: visible text, e.g. "Berger, Anna"
    - url: address of the record, rule or account
    - hint: full text with additional information, shown on pointing
      at the entry, e.g. "Berger, Anna, geb. 12.04.1968"
    """

    label: str
    url: str
    hint: str


def recent_for(user: SessionUser | None) -> tuple[str, list[RecentLink]]:
    """
    Compose the list of recently used objects for the navigation.

    Persons with access to records see the records they opened last.
    The administration sees the recall rules and accounts it changed
    last, as far as its role permits their administration.

    input arguments:
    - user: logged-in person, or None
    dependencies:
    - RecentService.records, RecentService.changes, url_for
    output arguments:
    Title and entries of the list; no entries without a person or
    without opened or changed objects
    """
    if user is None:
        return "", []
    if has_permission(user.role, Permission.PATIENT_READ):
        records = services().recent.records(user.id)
        return RECENT_RECORDS, [
            RecentLink(
                record.name,
                url_for("patients.record", patient_id=record.patient_id),
                f"{record.name}, geb. {format_date(record.birth_date)}",
            )
            for record in records
        ]
    targets = {}
    if has_permission(user.role, Permission.RULE_ADMINISTRATION):
        targets[ENTITY_RULE] = ("rules.edit_rule", "rule_id")
    if has_permission(user.role, Permission.USER_ADMINISTRATION):
        targets[ENTITY_ACCOUNT] = ("admin.user_edit", "user_id")
    links = []
    for change in services().recent.changes(user.id, targets):
        endpoint, argument = targets[change.kind]
        url = url_for(endpoint, **{argument: change.object_id})
        hint = f"{change.label}, {change.detail}"
        links.append(RecentLink(change.label, url, hint))
    return RECENT_CHANGES, links


def register_navigation(app: Flask) -> None:
    """
    Provide the navigation to all templates.

    input arguments:
    - app: Flask application
    dependencies:
    - navigation_for, recent_for, RecallService.overdue_count
    output arguments:
    none
    """

    @app.context_processor
    def inject_navigation() -> dict:
        """Add navigation, overdue hints (GR-28) and recent objects."""
        user = g.get("user")
        # Pages of server errors read nothing from the database, which
        # may be the cause of the error.
        reader = None if g.get("server_error") else user
        overdue = (
            services().recall.overdue_count()
            if reader is not None
            and has_permission(reader.role, Permission.DUE_LIST)
            else 0
        )
        title, links = recent_for(reader)
        return {
            "navigation": navigation_for(user),
            "overdue_count": overdue,
            "recent_title": title,
            "recent_links": links,
        }
