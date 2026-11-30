"""
Access protocol of PraxisRecall (NFA-03, GR-26).

Entries are only ever added. Accesses inside a business operation are
recorded in the same unit of work, so that both are saved together.
"""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import utc_now
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import AccessLogEntry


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
