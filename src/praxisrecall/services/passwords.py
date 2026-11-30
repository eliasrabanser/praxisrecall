"""
Password hashes for user accounts (NFA-01).

Passwords are stored only as salted hashes of an adaptive method.
Werkzeug uses scrypt by default (AE-11).
"""

from functools import lru_cache

from werkzeug.security import check_password_hash, generate_password_hash

_DUMMY_PASSWORD = "dummy-password-for-equal-timing"  # noqa: S105


def hash_password(password: str) -> str:
    """
    Create a salted hash of a password.

    input arguments:
    - password: password in plain text
    dependencies:
    - werkzeug.security.generate_password_hash
    output arguments:
    Hash including method and salt (str)
    """
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """
    Check a password against a stored hash.

    input arguments:
    - password_hash: stored hash
    - password: password entered at login
    dependencies:
    - werkzeug.security.check_password_hash
    output arguments:
    True if the password matches, otherwise False
    """
    return check_password_hash(password_hash, password)


@lru_cache(maxsize=4)
def shared_hash(password: str) -> str:
    """
    Return one hash per password and process (for test accounts only).

    The test accounts share a documented password; computing its hash
    once keeps the start of the application and the tests fast.

    input arguments:
    - password: password in plain text
    dependencies:
    - hash_password
    output arguments:
    Hash of the password (str)
    """
    return hash_password(password)


def spend_verification_time(password: str) -> None:
    """
    Check a password against a dummy hash and discard the result.

    Used for unknown, deactivated or locked accounts, so that the
    response time does not reveal whether a user name exists.

    input arguments:
    - password: password entered at login
    dependencies:
    - shared_hash, verify_password
    output arguments:
    none
    """
    verify_password(shared_hash(_DUMMY_PASSWORD), password)
