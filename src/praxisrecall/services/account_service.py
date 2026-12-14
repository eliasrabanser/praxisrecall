"""
User accounts, login and passwords (US-01, US-17, NFA-01, NFA-05).

The service applies the account rules of the domain to the stored
accounts. Every failed login produces the same neutral message, so that
it does not reveal whether a user name exists (US-01).
"""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy import func, select, update

from praxisrecall.domain.accounts import (
    LOGIN_FAILED_MESSAGE,
    SessionUser,
    display_name_for,
    is_locked,
    normalize_username,
    password_problems,
    register_failed_attempt,
    username_for,
)
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import utc_now
from praxisrecall.domain.errors import DomainError, ValidationError
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import UserAccount
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.passwords import (
    hash_password,
    shared_hash,
    spend_verification_time,
    verify_password,
)

#: Documented password of the test accounts (US-21, README).
TEST_PASSWORD = "PraxisRecall-Test"  # noqa: S105

#: Test accounts, one per role (US-21), named after the personas: title,
#: first name, last name and role; user name vorname.nachname (Ä-28).
TEST_ACCOUNTS = (
    ("Dr.", "Sabine", "Keller", Role.DOCTOR),
    (None, "Laura", "Weber", Role.MEDICAL_ASSISTANT),
    (None, "Thomas", "Brandt", Role.ADMINISTRATION),
)


#: Form fields of the password dialog and their German messages.
FIELD_CURRENT = "current_password"
FIELD_NEW = "new_password"
FIELD_REPEAT = "repeat_password"
_MSG_WRONG_CURRENT = "Das bisherige Passwort ist nicht korrekt."
_MSG_NO_MATCH = "Die Passwörter stimmen nicht überein."
_MSG_UNCHANGED = "Das neue Passwort muss sich vom bisherigen unterscheiden."


class AuthenticationError(DomainError):
    """A login failed; the message never says why (US-01, AE-16)."""

    default_message = LOGIN_FAILED_MESSAGE


def _session_user(account: UserAccount) -> SessionUser:
    """
    Convert a stored account into the view of the web layer.

    input arguments:
    - account: stored user account
    dependencies:
    - none
    output arguments:
    Logged-in person (SessionUser)
    """
    return SessionUser(
        id=account.id,
        username=account.username,
        display_name=account.display_name,
        role=account.role,
        must_change_password=account.must_change_password,
        shortcuts_enabled=account.shortcuts_enabled,
    )


class AccountService:
    """Use cases for user accounts, login and passwords."""

    def __init__(
        self, database: Database, clock: Callable[[], datetime] = utc_now
    ) -> None:
        """
        Create the service.

        input arguments:
        - database: practice database
        - clock: function that returns the current time in UTC
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database
        self._clock = clock

    def ensure_test_accounts(self) -> bool:
        """
        Create the test accounts if no account exists yet (US-21).

        Test accounts need not change their initial password (US-17).

        input arguments:
        - none
        dependencies:
        - TEST_ACCOUNTS, shared_hash, username_for, display_name_for
        output arguments:
        True if the test accounts were created, otherwise False
        """
        with self._database.unit_of_work(write=True) as uow:
            count = uow.session.scalar(select(func.count(UserAccount.id)))
            if count:
                return False
            now = self._clock()
            for title, first_name, last_name, role in TEST_ACCOUNTS:
                uow.session.add(
                    UserAccount(
                        username=username_for(first_name, last_name),
                        title=title,
                        first_name=first_name,
                        last_name=last_name,
                        display_name=display_name_for(
                            title, first_name, last_name
                        ),
                        role=role,
                        active=True,
                        password_hash=shared_hash(TEST_PASSWORD),
                        must_change_password=False,
                        is_test_account=True,
                        failed_attempts=0,
                        locked_until=None,
                        created_at=now,
                    )
                )
            return True

    def authenticate(self, username: str, password: str) -> SessionUser:
        """
        Log a person in (US-01, NFA-05).

        Unknown, deactivated and locked accounts are treated like a
        wrong password, so every failed login shows the same neutral
        message (AE-16). After five failed attempts the account is
        locked for 15 minutes.

        input arguments:
        - username: user name as entered
        - password: password as entered
        dependencies:
        - account rules of the domain, access protocol
        output arguments:
        The logged-in person (SessionUser); raises AuthenticationError
        """
        name = normalize_username(username)
        if not name or not password:
            raise AuthenticationError()
        now = self._clock()
        with self._database.unit_of_work(write=True) as uow:
            account = uow.session.scalar(
                select(UserAccount).where(UserAccount.username == name)
            )
            user = self._check_login(uow.session, account, password, now)
        if user is None:
            raise AuthenticationError()
        return user

    @staticmethod
    def _check_login(session, account, password, now) -> SessionUser | None:
        """
        Check the credentials and update counter, lock and protocol.

        input arguments:
        - session: session of the running writing unit of work
        - account: stored account, or None for an unknown user name
        - password: password as entered
        - now: point in time of the login (UTC)
        dependencies:
        - verify_password, register_failed_attempt, add_access_entry
        output arguments:
        The logged-in person, or None if the login failed
        """
        if account is None:
            spend_verification_time(password)
            return None
        if not account.active or is_locked(account.locked_until, now):
            spend_verification_time(password)
            add_access_entry(
                session, account.id, AccessAction.LOGIN_FAILED, now
            )
            return None
        if not verify_password(account.password_hash, password):
            attempts, locked_until = register_failed_attempt(
                account.failed_attempts, now
            )
            account.failed_attempts = attempts
            account.locked_until = locked_until
            add_access_entry(
                session, account.id, AccessAction.LOGIN_FAILED, now
            )
            if locked_until is not None:
                add_access_entry(
                    session, account.id, AccessAction.ACCOUNT_LOCKED, now
                )
            return None
        account.failed_attempts = 0
        account.locked_until = None
        add_access_entry(session, account.id, AccessAction.LOGIN, now)
        return _session_user(account)

    def session_user(self, user_id: int) -> SessionUser | None:
        """
        Load the person of a session if the account is still active.

        input arguments:
        - user_id: primary key stored in the session
        dependencies:
        - none
        output arguments:
        The logged-in person, or None for unknown or deactivated accounts
        """
        with self._database.unit_of_work() as uow:
            account = uow.session.get(UserAccount, user_id)
            if account is None or not account.active:
                return None
            return _session_user(account)

    def set_shortcuts(self, user_id: int, enabled: bool) -> None:
        """
        Switch the keyboard shortcuts of a person on or off (Ä-05, AE-38).

        The switch is a personal setting, not a change of the account:
        it leaves the version counter alone, so a form of the user
        administration opened at the same time stays valid (AE-05).

        input arguments:
        - user_id: primary key of the account of the logged-in person
        - enabled: True to switch the shortcuts on, False to switch
          them off
        dependencies:
        - none
        output arguments:
        none
        """
        with self._database.unit_of_work(write=True) as uow:
            uow.session.execute(
                update(UserAccount)
                .where(UserAccount.id == user_id)
                .values(shortcuts_enabled=enabled)
            )

    def change_password(
        self, user_id: int, current: str, new: str, repetition: str
    ) -> None:
        """
        Change the password of the logged-in person (US-17, D11).

        input arguments:
        - user_id: primary key of the account
        - current: current password
        - new: new password
        - repetition: repetition of the new password
        dependencies:
        - password_problems, hash_password, add_access_entry
        output arguments:
        none; raises ValidationError with a message per field
        """
        with self._database.unit_of_work(write=True) as uow:
            account = uow.session.get(UserAccount, user_id)
            errors = {}
            if not verify_password(account.password_hash, current):
                errors[FIELD_CURRENT] = _MSG_WRONG_CURRENT
            problems = password_problems(new, account.username)
            if problems:
                errors[FIELD_NEW] = " ".join(problems)
            elif new != repetition:
                errors[FIELD_REPEAT] = _MSG_NO_MATCH
            elif verify_password(account.password_hash, new):
                errors[FIELD_NEW] = _MSG_UNCHANGED
            if errors:
                raise ValidationError(errors)
            account.password_hash = hash_password(new)
            account.must_change_password = False
            add_access_entry(
                uow.session,
                account.id,
                AccessAction.PASSWORD_CHANGED,
                self._clock(),
            )
