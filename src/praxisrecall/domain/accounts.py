"""
Business rules for user accounts and sessions (US-01, US-17, NFA-05).

The functions are free of side effects; the account service applies
them to the stored user accounts.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from praxisrecall.domain.roles import Role

#: Failed attempts after which an account is locked (US-01, NFA-05).
MAX_FAILED_ATTEMPTS = 5
#: Duration of the lock after too many failed attempts.
LOCK_DURATION = timedelta(minutes=15)
#: Inactivity after which a session ends (US-01, NFA-05).
SESSION_TIMEOUT = timedelta(minutes=15)
#: Minimum length of a password (specification, table 6, D11).
MIN_PASSWORD_LENGTH = 12
#: Maximum length of text fields (specification, table 6).
MAX_TEXT_LENGTH = 200

#: Allowed user names after normalization (dialog D11).
_USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,60}")

#: Message of rule GR-25.
LAST_ADMINISTRATOR_MESSAGE = (
    "Mindestens ein aktives Konto mit der Rolle Administration muss "
    "bestehen bleiben."
)

#: Neutral message for every failed login (US-01, specification D01).
LOGIN_FAILED_MESSAGE = "Anmeldung nicht möglich. Bitte Eingaben prüfen."


@dataclass(frozen=True)
class SessionUser:
    """
    Logged-in person as known to the web layer.

    attributes:
    - id: primary key of the user account
    - username: login name
    - display_name: name shown in the navigation
    - role: role of the account
    - must_change_password: True until the initial password is changed
    """

    id: int
    username: str
    display_name: str
    role: Role
    must_change_password: bool


def normalize_username(raw: str) -> str:
    """
    Normalize a user name for storage and comparison.

    input arguments:
    - raw: user name as entered
    dependencies:
    - none
    output arguments:
    User name without surrounding spaces in lower case
    """
    return raw.strip().lower()


def is_locked(locked_until: datetime | None, now: datetime) -> bool:
    """
    Check whether an account is currently locked.

    input arguments:
    - locked_until: end of the lock, or None if not locked
    - now: current point in time
    dependencies:
    - none
    output arguments:
    True while the lock lasts, otherwise False
    """
    return locked_until is not None and now < locked_until


def register_failed_attempt(
    failed_attempts: int, now: datetime
) -> tuple[int, datetime | None]:
    """
    Count a failed login and lock the account at the limit (NFA-05).

    After the lock the counter starts again, so that the account gets
    the full number of attempts once the lock has expired.

    input arguments:
    - failed_attempts: failed attempts so far
    - now: point in time of the failed attempt
    dependencies:
    - none
    output arguments:
    Tuple of the new counter and the end of the lock (or None)
    """
    attempts = failed_attempts + 1
    if attempts >= MAX_FAILED_ATTEMPTS:
        return 0, now + LOCK_DURATION
    return attempts, None


def session_expired(last_activity: datetime, now: datetime) -> bool:
    """
    Check whether a session has ended because of inactivity (NFA-05).

    input arguments:
    - last_activity: point in time of the last activity
    - now: current point in time
    dependencies:
    - none
    output arguments:
    True if 15 minutes or more passed without activity
    """
    return now - last_activity >= SESSION_TIMEOUT


def password_problems(password: str, username: str) -> list[str]:
    """
    Check a new password against the rules of dialog D11.

    input arguments:
    - password: new password
    - username: user name of the account
    dependencies:
    - none
    output arguments:
    German messages of all violated rules (empty if valid)
    """
    problems = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append("Das Passwort muss mindestens 12 Zeichen lang sein.")
    if len(password) > MAX_TEXT_LENGTH:
        problems.append("Bitte höchstens 200 Zeichen eingeben.")
    if normalize_username(password) == normalize_username(username):
        problems.append(
            "Das Passwort darf nicht dem Benutzernamen entsprechen."
        )
    return problems


def username_problems(username: str) -> list[str]:
    """
    Check a normalized user name for a new account (dialog D11).

    input arguments:
    - username: user name after normalize_username
    dependencies:
    - none
    output arguments:
    German messages of the violated rules (empty if valid)
    """
    if not username:
        return ["Bitte dieses Feld ausfüllen."]
    if not _USERNAME_PATTERN.fullmatch(username):
        return [
            "Bitte 3 bis 60 Zeichen eingeben: Buchstaben ohne Umlaute, "
            "Ziffern, Punkt, Binde- oder Unterstrich."
        ]
    return []


def display_name_problems(display_name: str) -> list[str]:
    """
    Check the name shown for an account (specification, table 6).

    input arguments:
    - display_name: name as entered
    dependencies:
    - none
    output arguments:
    German messages of the violated rules (empty if valid)
    """
    stripped = display_name.strip()
    if not stripped:
        return ["Bitte dieses Feld ausfüllen."]
    if len(stripped) > MAX_TEXT_LENGTH:
        return ["Bitte höchstens 200 Zeichen eingeben."]
    return []


def removes_last_administrator(
    is_active_administrator: bool,
    stays_active_administrator: bool,
    other_active_administrators: int,
) -> bool:
    """
    Check whether a change would remove the last administrator (GR-25).

    input arguments:
    - is_active_administrator: account is now an active administrator
    - stays_active_administrator: account stays one after the change
    - other_active_administrators: number of other active
      administrator accounts
    dependencies:
    - none
    output arguments:
    True if no active administrator account would remain
    """
    return (
        is_active_administrator
        and not stays_active_administrator
        and other_active_administrators == 0
    )
