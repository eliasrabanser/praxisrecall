"""
Actions recorded in the access protocol (NFA-03, US-19).

Besides every access to a patient record, the protocol records logins
and logouts, so that unauthorized access attempts become visible.
"""

from enum import StrEnum


class AccessAction(StrEnum):
    """Recorded action; the label is shown in the access protocol."""

    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    ACCOUNT_LOCKED = "account_locked"
    LOGOUT = "logout"
    SESSION_EXPIRED = "session_expired"
    # Name of an action, not a secret.
    PASSWORD_CHANGED = "password_changed"  # noqa: S105
    PATIENT_VIEWED = "patient_viewed"
    PATIENT_CREATED = "patient_created"
    PATIENT_UPDATED = "patient_updated"
    CONSENT_CHANGED = "consent_changed"
    ENTRY_CREATED = "entry_created"
    ENTRY_UPDATED = "entry_updated"

    @property
    def label(self) -> str:
        """Return the German name of the action."""
        return _LABELS[self]


_LABELS = {
    AccessAction.LOGIN: "Anmeldung",
    AccessAction.LOGIN_FAILED: "Anmeldung fehlgeschlagen",
    AccessAction.ACCOUNT_LOCKED: "Konto gesperrt",
    AccessAction.LOGOUT: "Abmeldung",
    AccessAction.SESSION_EXPIRED: "Sitzung abgelaufen",
    AccessAction.PASSWORD_CHANGED: "Passwort geändert",
    AccessAction.PATIENT_VIEWED: "Akte geöffnet",
    AccessAction.PATIENT_CREATED: "Patient:in angelegt",
    AccessAction.PATIENT_UPDATED: "Stammdaten geändert",
    AccessAction.CONSENT_CHANGED: "Einwilligung geändert",
    AccessAction.ENTRY_CREATED: "Akteneintrag angelegt",
    AccessAction.ENTRY_UPDATED: "Akteneintrag geändert",
}
