"""
Persistent classes of PraxisRecall.

The business objects of the specification (data model, chapter 2) are
added iteration by iteration. SystemInfo holds technical data of the
installation, UserAccount and AccessLogEntry implement the classes
Benutzer and Zugriffsprotokolleintrag of the data model.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DDL, Enum, ForeignKey, String, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.versioning import VersionedMixin

#: Version of the database schema; increased with every schema change.
SCHEMA_VERSION = 2


def _enum_column(enum_class: type[StrEnum]) -> Enum:
    """
    Create a column type that stores the values of a string enum.

    input arguments:
    - enum_class: enumeration with string values
    dependencies:
    - none
    output arguments:
    SQLAlchemy column type (Enum)
    """
    return Enum(
        enum_class,
        native_enum=False,
        length=40,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


class Base(DeclarativeBase):
    """Declarative base class of all persistent classes."""


class SystemInfo(Base):
    """
    Technical data of the installation (exactly one row).

    The schema version prepares later updates of the database. The
    start counter shows that the data survive restarts, crashes and
    updates of the program (NFA-24).

    attributes:
    - id: primary key, always 1
    - schema_version: version of the database schema
    - first_start_at: first start, i.e. creation of the database (UTC)
    - last_start_at: latest start (UTC)
    - start_count: number of starts so far
    """

    __tablename__ = "system_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    schema_version: Mapped[int]
    first_start_at: Mapped[datetime]
    last_start_at: Mapped[datetime]
    start_count: Mapped[int]


class UserAccount(VersionedMixin, Base):
    """
    User account of a member of the practice staff (Benutzer).

    Accounts are deactivated instead of deleted (GR-25). Passwords are
    stored as salted hashes only (NFA-01).

    attributes:
    - id: primary key
    - username: unique login name in lower case
    - display_name: name shown in the navigation
    - role: role according to the permission matrix
    - active: False for deactivated accounts
    - password_hash: salted hash of the password
    - must_change_password: True until the initial password is changed
    - is_test_account: True for the test accounts of US-21
    - failed_attempts: failed logins since the last success or lock
    - locked_until: end of a lock after failed logins (UTC), or None
    - created_at: creation of the account (UTC)
    """

    __tablename__ = "user_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(_enum_column(Role))
    active: Mapped[bool]
    password_hash: Mapped[str] = mapped_column(String(300))
    must_change_password: Mapped[bool]
    is_test_account: Mapped[bool]
    failed_attempts: Mapped[int]
    locked_until: Mapped[datetime | None]
    created_at: Mapped[datetime]


class AccessLogEntry(Base):
    """
    Entry of the access protocol (Zugriffsprotokolleintrag, NFA-03).

    Entries are immutable (GR-26); database triggers reject every
    change and deletion.

    attributes:
    - id: primary key
    - occurred_at: point in time of the access (UTC)
    - user_id: user account that performed the action
    - action: recorded action
    - patient_id: affected patient record, or None; the foreign key
      follows with the patient table in iteration 1
    """

    __tablename__ = "access_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime]
    user_id: Mapped[int] = mapped_column(ForeignKey("user_account.id"))
    action: Mapped[AccessAction] = mapped_column(_enum_column(AccessAction))
    patient_id: Mapped[int | None]


_IMMUTABLE_MESSAGE = "Protokolleinträge sind unveränderlich (GR-26)."
for _operation in ("UPDATE", "DELETE"):
    event.listen(
        AccessLogEntry.__table__,
        "after_create",
        DDL(
            f"CREATE TRIGGER access_log_no_{_operation.lower()} "
            f"BEFORE {_operation} ON access_log "
            f"BEGIN SELECT RAISE(ABORT, '{_IMMUTABLE_MESSAGE}'); END"
        ),
    )
