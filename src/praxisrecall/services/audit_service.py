"""
Access protocol of PraxisRecall (NFA-03, GR-26).

Entries are only ever added. Accesses inside a business operation are
recorded in the same unit of work, so that both are saved together.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import utc_now
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import AccessLogEntry, UserAccount

#: Entries per page of the access protocol (D13).
PAGE_SIZE = 50


@dataclass(frozen=True)
class AccessLogView:
    """
    Entry of the access protocol as shown to the administration (US-19).

    The view contains no medical content.

    attributes:
    - occurred_at: point in time of the action (UTC)
    - user_name: name of the person who performed the action
    - username: user name of that person
    - action: recorded action
    - patient_id: affected patient record, or None
    """

    occurred_at: datetime
    user_name: str
    username: str
    action: AccessAction
    patient_id: int | None


@dataclass(frozen=True)
class AccessLogPage:
    """
    One page of the filtered access protocol.

    attributes:
    - entries: entries of the page, newest first
    - page: number of the page, starting with 1
    - has_next: True if older entries follow
    """

    entries: list[AccessLogView]
    page: int
    has_next: bool


def add_access_entry(
    session: Session,
    user_id: int,
    action: AccessAction,
    occurred_at: datetime,
    patient_id: int | None = None,
) -> None:
    """
    Add an entry to the access protocol of the running unit of work.

    input arguments:
    - session: session of the running writing unit of work
    - user_id: user account that performed the action
    - action: recorded action
    - occurred_at: point in time of the action (UTC)
    - patient_id: affected patient record, or None
    dependencies:
    - AccessLogEntry
    output arguments:
    none
    """
    session.add(
        AccessLogEntry(
            occurred_at=occurred_at,
            user_id=user_id,
            action=action,
            patient_id=patient_id,
        )
    )


class AuditService:
    """Use cases of the access protocol."""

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

    def record(
        self,
        user_id: int,
        action: AccessAction,
        patient_id: int | None = None,
    ) -> None:
        """
        Record an access in its own writing unit of work.

        input arguments:
        - user_id: user account that performed the action
        - action: recorded action
        - patient_id: affected patient record, or None
        dependencies:
        - add_access_entry
        output arguments:
        none
        """
        with self._database.unit_of_work(write=True) as uow:
            add_access_entry(
                uow.session, user_id, action, self._clock(), patient_id
            )

    def entries(
        self,
        user_id: int | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        page: int = 1,
    ) -> AccessLogPage:
        """
        Read one page of the access protocol, newest first (US-19).

        input arguments:
        - user_id: only entries of this account, or None for all
        - start: only entries at or after this point in time (UTC)
        - end: only entries before this point in time (UTC)
        - page: number of the page, starting with 1
        dependencies:
        - PAGE_SIZE
        output arguments:
        Page of the protocol (AccessLogPage)
        """
        page = max(page, 1)
        query = select(AccessLogEntry, UserAccount).join(
            UserAccount, AccessLogEntry.user_id == UserAccount.id
        )
        if user_id is not None:
            query = query.where(AccessLogEntry.user_id == user_id)
        if start is not None:
            query = query.where(AccessLogEntry.occurred_at >= start)
        if end is not None:
            query = query.where(AccessLogEntry.occurred_at < end)
        query = (
            query.order_by(
                AccessLogEntry.occurred_at.desc(), AccessLogEntry.id.desc()
            )
            .offset((page - 1) * PAGE_SIZE)
            .limit(PAGE_SIZE + 1)
        )
        with self._database.unit_of_work() as uow:
            rows = uow.session.execute(query).all()
        entries = [
            AccessLogView(
                occurred_at=entry.occurred_at,
                user_name=account.display_name,
                username=account.username,
                action=entry.action,
                patient_id=entry.patient_id,
            )
            for entry, account in rows[:PAGE_SIZE]
        ]
        return AccessLogPage(
            entries=entries, page=page, has_next=len(rows) > PAGE_SIZE
        )
