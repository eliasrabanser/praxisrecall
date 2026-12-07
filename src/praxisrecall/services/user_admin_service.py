"""
Administration of user accounts (US-17, dialog D11, GR-25).

Accounts are created, assigned to a role and deactivated, but never
deleted. Every creation and change is recorded in the change history.
The user name is built from first and last name as vorname.nachname and
follows a change of the name (Ä-28).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from praxisrecall.domain.accounts import (
    LAST_ADMINISTRATOR_MESSAGE,
    display_name_for,
    is_locked,
    password_problems,
    person_name_problems,
    removes_last_administrator,
    unique_username,
    username_for,
)
from praxisrecall.domain.clock import utc_now
from praxisrecall.domain.errors import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.database import NAME_COLLATION, Database
from praxisrecall.persistence.models import UserAccount
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.history_service import record_change
from praxisrecall.services.passwords import hash_password

#: Kind of entry in the change history.
ENTITY_TYPE = "user_account"
#: Form fields of dialog D11.
FIELD_ROLE = "role"
FIELD_INITIAL = "initial_password"
_MSG_ROLE = "Bitte eine Rolle auswählen."


@dataclass(frozen=True)
class AccountView:
    """
    User account as shown in the user administration.

    attributes:
    - id: primary key
    - username: login name vorname.nachname
    - title: academic title, or None
    - first_name: first name
    - last_name: last name
    - display_name: title, first and last name
    - role: role of the account
    - active: False for deactivated accounts
    - locked: True while a lock after failed logins lasts
    - locked_until: end of the current lock (UTC), or None
    - is_test_account: True for the test accounts of US-21
    - must_change_password: True until the initial password is changed
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    username: str
    title: str | None
    first_name: str
    last_name: str
    display_name: str
    role: Role
    active: bool
    locked: bool
    locked_until: datetime | None
    is_test_account: bool
    must_change_password: bool
    version: int


def _snapshot(account: UserAccount) -> dict:
    """
    Describe an account for the change history (without password hash).

    input arguments:
    - account: stored user account
    dependencies:
    - none
    output arguments:
    Content of the account (dict)
    """
    return {
        "username": account.username,
        "title": account.title,
        "first_name": account.first_name,
        "last_name": account.last_name,
        "display_name": account.display_name,
        "role": account.role.value,
        "active": account.active,
        "must_change_password": account.must_change_password,
    }


def _check_fields(
    title: str | None, first_name: str, last_name: str, role: Role | None
) -> dict[str, str]:
    """
    Check the fields shared by creating and editing an account.

    input arguments:
    - title: selected title, or None
    - first_name: first name as entered
    - last_name: last name as entered
    - role: selected role, or None
    dependencies:
    - person_name_problems
    output arguments:
    German message per invalid field (dict)
    """
    errors = person_name_problems(title, first_name, last_name)
    if role is None:
        errors[FIELD_ROLE] = _MSG_ROLE
    return errors


def _set_name(
    session, account: UserAccount, title, first_name, last_name
) -> None:
    """
    Set the names of an account and build its user name (Ä-28).

    input arguments:
    - session: session of the running writing unit of work
    - account: account to change (new or stored)
    - title: academic title, or None
    - first_name, last_name: names as entered
    dependencies:
    - username_for, unique_username, display_name_for
    output arguments:
    none
    """
    account.title = title or None
    account.first_name = first_name.strip()
    account.last_name = last_name.strip()
    account.display_name = display_name_for(
        account.title, account.first_name, account.last_name
    )
    base = username_for(account.first_name, account.last_name)
    if account.username and account.username.rstrip("0123456789") == base:
        return
    taken = session.scalars(
        select(UserAccount.username).where(
            UserAccount.username.startswith(base, autoescape=True)
        )
    )
    account.username = unique_username(base, set(taken))


class UserAdministrationService:
    """Use cases of the user administration (D11)."""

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

    def _view(self, account: UserAccount) -> AccountView:
        """
        Convert a stored account into its view.

        input arguments:
        - account: stored user account
        dependencies:
        - is_locked
        output arguments:
        View of the account (AccountView)
        """
        locked = is_locked(account.locked_until, self._clock())
        return AccountView(
            id=account.id,
            username=account.username,
            title=account.title,
            first_name=account.first_name,
            last_name=account.last_name,
            display_name=account.display_name,
            role=account.role,
            active=account.active,
            locked=locked,
            locked_until=account.locked_until if locked else None,
            is_test_account=account.is_test_account,
            must_change_password=account.must_change_password,
            version=account.version,
        )

    def accounts(self) -> list[AccountView]:
        """
        List all accounts by last and first name (DIN 5007, AE-22).

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        Views of all accounts (list)
        """
        with self._database.unit_of_work() as uow:
            accounts = uow.session.scalars(
                select(UserAccount).order_by(
                    UserAccount.last_name.collate(NAME_COLLATION),
                    UserAccount.first_name.collate(NAME_COLLATION),
                )
            )
            return [self._view(account) for account in accounts]

    def account(self, user_id: int) -> AccountView:
        """
        Load one account.

        input arguments:
        - user_id: primary key of the account
        dependencies:
        - none
        output arguments:
        View of the account; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            account = uow.session.get(UserAccount, user_id)
            if account is None:
                raise NotFoundError()
            return self._view(account)

    def create_account(
        self,
        admin_id: int,
        title: str | None,
        first_name: str,
        last_name: str,
        role: Role | None,
        initial_password: str,
    ) -> AccountView:
        """
        Create an account with initial password (US-17, Ä-28).

        The user name is built as vorname.nachname; if it is taken, the
        smallest free number from 2 is added. The person must change the
        initial password at the first login.

        input arguments:
        - admin_id: administrator creating the account
        - title: selected title, or None
        - first_name: first name as entered
        - last_name: last name as entered
        - role: selected role, or None
        - initial_password: initial password
        dependencies:
        - account rules of the domain, _set_name, record_change
        output arguments:
        View of the new account; raises ValidationError
        """
        errors = _check_fields(title, first_name, last_name, role)
        username = username_for(first_name, last_name)
        problems = password_problems(initial_password, username)
        if problems:
            errors[FIELD_INITIAL] = " ".join(problems)
        if errors:
            raise ValidationError(errors)
        with self._database.unit_of_work(write=True) as uow:
            now = self._clock()
            account = UserAccount(
                username="",
                role=role,
                active=True,
                password_hash=hash_password(initial_password),
                must_change_password=True,
                is_test_account=False,
                failed_attempts=0,
                locked_until=None,
                created_at=now,
            )
            _set_name(uow.session, account, title, first_name, last_name)
            uow.session.add(account)
            uow.session.flush()
            record_change(
                uow.session,
                admin_id,
                ENTITY_TYPE,
                account.id,
                None,
                _snapshot(account),
                now,
            )
            return self._view(account)

    def update_account(
        self,
        admin_id: int,
        user_id: int,
        expected_version: int,
        names: tuple[str | None, str, str],
        role: Role | None,
        active: bool,
    ) -> AccountView:
        """
        Change name, role and status of an account (US-17, GR-25).

        A changed first or last name changes the user name (Ä-28).

        input arguments:
        - admin_id: administrator changing the account
        - user_id: primary key of the account
        - expected_version: version the form was opened with (GR-08)
        - names: title (or None), first name and last name as entered
        - role: selected role, or None
        - active: False to deactivate the account
        dependencies:
        - ensure_version, removes_last_administrator, _set_name,
          record_change
        output arguments:
        View of the changed account; raises NotFoundError,
        ConcurrentModificationError, ValidationError or ConflictError
        """
        errors = _check_fields(*names, role)
        with self._database.unit_of_work(write=True) as uow:
            account = uow.session.get(UserAccount, user_id)
            if account is None:
                raise NotFoundError()
            ensure_version(account, expected_version)
            if errors:
                raise ValidationError(errors)
            is_admin = account.active and account.role is Role.ADMINISTRATION
            stays_admin = active and role is Role.ADMINISTRATION
            others = uow.session.scalar(
                select(func.count(UserAccount.id)).where(
                    UserAccount.id != user_id,
                    UserAccount.active.is_(True),
                    UserAccount.role == Role.ADMINISTRATION,
                )
            )
            if removes_last_administrator(is_admin, stays_admin, others):
                raise ConflictError(LAST_ADMINISTRATOR_MESSAGE)
            before = _snapshot(account)
            _set_name(uow.session, account, *names)
            account.role = role
            account.active = active
            after = _snapshot(account)
            if after != before:
                record_change(
                    uow.session,
                    admin_id,
                    ENTITY_TYPE,
                    account.id,
                    before,
                    after,
                    self._clock(),
                )
            return self._view(account)

    def reset_password(
        self, admin_id: int, user_id: int, initial_password: str
    ) -> None:
        """
        Set a new initial password and lift a lock (US-17).

        input arguments:
        - admin_id: administrator resetting the password
        - user_id: primary key of the account
        - initial_password: new initial password
        dependencies:
        - password_problems, hash_password, record_change
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            account = uow.session.get(UserAccount, user_id)
            if account is None:
                raise NotFoundError()
            problems = password_problems(initial_password, account.username)
            if problems:
                raise ValidationError({FIELD_INITIAL: " ".join(problems)})
            before = _snapshot(account)
            account.password_hash = hash_password(initial_password)
            account.must_change_password = True
            account.failed_attempts = 0
            account.locked_until = None
            record_change(
                uow.session,
                admin_id,
                ENTITY_TYPE,
                account.id,
                before,
                {**_snapshot(account), "password_reset": True},
                self._clock(),
            )

    def unlock_account(self, admin_id: int, user_id: int) -> bool:
        """
        Lift a lock after failed logins before it expires (change Ä-01).

        input arguments:
        - admin_id: administrator lifting the lock
        - user_id: primary key of the account
        dependencies:
        - is_locked, record_change
        output arguments:
        True if a lock was lifted, False if the account was not locked;
        raises NotFoundError
        """
        now = self._clock()
        with self._database.unit_of_work(write=True) as uow:
            account = uow.session.get(UserAccount, user_id)
            if account is None:
                raise NotFoundError()
            if not is_locked(account.locked_until, now):
                return False
            before = {
                **_snapshot(account),
                "locked_until": account.locked_until.isoformat(),
            }
            account.failed_attempts = 0
            account.locked_until = None
            record_change(
                uow.session,
                admin_id,
                ENTITY_TYPE,
                account.id,
                before,
                {**_snapshot(account), "locked_until": None},
                now,
            )
            return True
