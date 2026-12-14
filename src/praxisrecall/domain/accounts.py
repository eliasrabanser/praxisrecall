"""
Business rules for user accounts and sessions (US-01, US-17, NFA-05).

The functions are free of side effects; the account service applies
them to the stored user accounts.
"""

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timedelta

from praxisrecall.domain.patients import (
    MAX_TEXT_LENGTH,
    MSG_NAME,
    MSG_REQUIRED,
    is_valid_name,
)
from praxisrecall.domain.roles import Role

#: Failed attempts after which an account is locked (US-01, NFA-05).
MAX_FAILED_ATTEMPTS = 5
#: Duration of the lock after too many failed attempts.
LOCK_DURATION = timedelta(minutes=15)
#: Inactivity after which a session ends (US-01, NFA-05).
SESSION_TIMEOUT = timedelta(minutes=15)
#: Minimum length of a password (specification, table 6, D11).
MIN_PASSWORD_LENGTH = 12

#: Academic titles offered in dialog D11; no title is also allowed (Ä-28).
TITLES = ("Dr.",)
#: Maximum length of a user name.
MAX_USERNAME_LENGTH = 60
#: Message for a title that is not offered.
MSG_TITLE = "Bitte einen Titel aus der Liste wählen."
#: Letters spelled out in user names, as in e-mail addresses; other
#: accents are dropped.
_SPELLED_OUT = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "æ": "ae",
        "ø": "oe",
        "œ": "oe",
        "ı": "i",
        "ł": "l",
        "đ": "d",
    }
)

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
    - shortcuts_enabled: True while the keyboard shortcuts of the
      navigation are switched on (Ä-05, AE-38)
    """

    id: int
    username: str
    display_name: str
    role: Role
    must_change_password: bool
    shortcuts_enabled: bool = True


def normalize_username(raw: str) -> str:
    """
    Normalize a user name for storage and comparison.

    Upper case and umlauts as entered at the login still find the
    account, e.g. "Jürgen.Müller" finds "juergen.mueller".

    input arguments:
    - raw: user name as entered
    dependencies:
    - none
    output arguments:
    User name without surrounding spaces in lower case, umlauts spelled
    out
    """
    return raw.strip().casefold().translate(_SPELLED_OUT)


def _username_part(name: str) -> str:
    """
    Write a first or last name with the characters of a user name.

    input arguments:
    - name: first or last name
    dependencies:
    - none
    output arguments:
    Lower-case letters a to z; spaces and hyphens become one hyphen
    """
    text = unicodedata.normalize("NFKD", normalize_username(name))
    characters = [
        char if "a" <= char <= "z" else "-"
        for char in text
        if "a" <= char <= "z" or char in " -"
    ]
    return re.sub("-+", "-", "".join(characters)).strip("-")


def username_for(first_name: str, last_name: str) -> str:
    """
    Build the user name of an account as vorname.nachname (Ä-28).

    input arguments:
    - first_name: first name of the person
    - last_name: last name of the person
    dependencies:
    - _username_part
    output arguments:
    User name, e.g. "juergen.mueller-schmidt" for Jürgen Müller-Schmidt
    """
    parts = [_username_part(first_name), _username_part(last_name)]
    name = ".".join(part for part in parts if part)[:MAX_USERNAME_LENGTH]
    return name.rstrip(".-") or "benutzer"


def unique_username(base: str, taken: Collection[str]) -> str:
    """
    Make a user name unique with the smallest free number from 2.

    input arguments:
    - base: user name built from the name (username_for)
    - taken: user names of the other accounts
    dependencies:
    - none
    output arguments:
    The base name, or e.g. "laura.weber2" if it is taken
    """
    if base not in taken:
        return base
    number = 2
    while f"{base}{number}" in taken:
        number += 1
    return f"{base}{number}"


def display_name_for(
    title: str | None, first_name: str, last_name: str
) -> str:
    """
    Build the name shown for an account, e.g. "Dr. Sabine Keller".

    input arguments:
    - title: academic title, or None
    - first_name: first name
    - last_name: last name
    dependencies:
    - none
    output arguments:
    Title, first and last name separated by spaces (str)
    """
    parts = (title, first_name.strip(), last_name.strip())
    return " ".join(part for part in parts if part)


def split_display_name(display_name: str) -> tuple[str | None, str, str]:
    """
    Split a former name field into title, first and last name.

    Used once when a database of an earlier version is updated; the
    last word becomes the last name.

    input arguments:
    - display_name: name as stored by earlier versions
    dependencies:
    - TITLES
    output arguments:
    Tuple of title (or None), first name and last name
    """
    words = display_name.split()
    title = None
    if words and words[0] in TITLES:
        title, words = words[0], words[1:]
    if len(words) < 2:
        return title, " ".join(words), ""
    return title, " ".join(words[:-1]), words[-1]


def person_name_problems(
    title: str | None, first_name: str, last_name: str
) -> dict[str, str]:
    """
    Check title, first and last name of an account (D11, Ä-28).

    input arguments:
    - title: selected title, or None for no title
    - first_name: first name as entered
    - last_name: last name as entered
    dependencies:
    - is_valid_name, TITLES
    output arguments:
    German message per invalid field: title, first_name, last_name
    """
    errors = {}
    if title and title not in TITLES:
        errors["title"] = MSG_TITLE
    for field, value in (("first_name", first_name), ("last_name", last_name)):
        stripped = value.strip()
        if not stripped:
            errors[field] = MSG_REQUIRED
        elif not is_valid_name(stripped):
            errors[field] = MSG_NAME
    return errors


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
