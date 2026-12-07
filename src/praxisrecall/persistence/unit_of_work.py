"""
Units of work as transaction boundaries (AE-04).

Every business operation runs in exactly one unit of work. It collects
what the operation reads and changes and saves the changes together in
one transaction, following the Unit of Work pattern (Fowler, 2003).
"""

from types import TracebackType

from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.orm.exc import StaleDataError

from praxisrecall.domain.errors import ConcurrentModificationError
from praxisrecall.persistence.gate import MaintenanceGate


class UnitOfWork:
    """
    Transaction boundary of one business operation.

    A writing unit of work commits its changes when the block ends
    without error. A reading unit of work never saves anything; the
    objects it loaded stay readable after the block, e.g. for a
    template. Lazy loading after the block is not possible, so services
    load everything a view needs inside the block.

    attributes:
    - write: True if the unit of work may change data
    - session: SQLAlchemy session while the block is running
    """

    def __init__(
        self,
        session_factory: sessionmaker,
        write: bool,
        gate: MaintenanceGate | None = None,
    ) -> None:
        """
        Prepare a unit of work; the transaction starts with the block.

        input arguments:
        - session_factory: factory for sessions of the database
        - write: True for a writing unit of work
        - gate: gate the block passes, so that it never overlaps with a
          restore (NFA-17), or None
        dependencies:
        - none
        output arguments:
        none
        """
        self._session_factory = session_factory
        self._gate = gate
        self.write = write
        self.session: Session | None = None

    def __enter__(self) -> "UnitOfWork":
        """
        Open the session and start the transaction immediately.

        Starting at once makes the first read part of the transaction
        and lets a writing unit of work take the write lock right away.
        During a restore the block waits at the gate first.

        input arguments:
        - none
        dependencies:
        - MaintenanceGate.enter
        output arguments:
        The unit of work itself
        """
        if self._gate is not None:
            self._gate.enter()
        try:
            self.session = self._session_factory()
            self.session.connection()
        except BaseException:
            if self.session is not None:
                self.session.close()
                self.session = None
            if self._gate is not None:
                self._gate.leave()
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """
        Commit or discard the changes and close the session.

        input arguments:
        - exc_type, exc_value, traceback: exception raised in the block
        dependencies:
        - none
        output arguments:
        none; raises ConcurrentModificationError if a version check in
        an UPDATE statement fails (GR-08)
        """
        session = self.session
        try:
            if exc_type is None and self.write:
                try:
                    session.commit()
                except StaleDataError as error:
                    session.rollback()
                    raise ConcurrentModificationError() from error
            else:
                if exc_type is None:
                    # Detach the loaded objects first, so that the
                    # rollback does not expire their attributes.
                    session.expunge_all()
                session.rollback()
        finally:
            session.close()
            self.session = None
            if self._gate is not None:
                self._gate.leave()
