"""
Gate between units of work and maintenance tasks (NFA-17, AE-33).

Units of work pass the gate side by side. A maintenance task such as
the restore of a backup closes it: units of work that start afterwards
wait in front of the gate, and the task begins only when the running
ones have ended. So no request reads a database that is just being
replaced, and no change gets lost between the backup taken before a
restore and the restore itself. The thread of the task passes the
closed gate, and a thread that is already inside may enter again, so
nested units of work never wait for each other.
"""

import threading
from collections.abc import Iterator
from contextlib import contextmanager


class MaintenanceGate:
    """Lets units of work run side by side and a maintenance task alone."""

    def __init__(self) -> None:
        """
        Create an open gate.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self._condition = threading.Condition()
        self._inside = 0
        self._owner: int | None = None
        self._local = threading.local()

    def enter(self) -> None:
        """
        Pass the gate; wait while a maintenance task runs.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        depth = getattr(self._local, "depth", 0)
        if depth == 0:
            counted = threading.get_ident() != self._owner
            if counted:
                with self._condition:
                    self._condition.wait_for(lambda: self._owner is None)
                    self._inside += 1
            self._local.counted = counted
        self._local.depth = depth + 1

    def leave(self) -> None:
        """
        Leave the gate after passing it with enter().

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self._local.depth -= 1
        if self._local.depth == 0 and self._local.counted:
            with self._condition:
                self._inside -= 1
                self._condition.notify_all()

    @contextmanager
    def passage(self) -> Iterator[None]:
        """
        Pass the gate for the duration of a with block.

        input arguments:
        - none
        dependencies:
        - enter, leave
        output arguments:
        Context manager without value
        """
        self.enter()
        try:
            yield
        finally:
            self.leave()

    def held(self) -> bool:
        """
        Check whether the current thread runs a maintenance task.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        True inside the with block of closed() of this thread
        """
        return self._owner == threading.get_ident()

    @contextmanager
    def closed(self, timeout: float) -> Iterator[None]:
        """
        Close the gate for a maintenance task in a with block.

        input arguments:
        - timeout: longest wait in seconds, first for another task and
          then for the units of work that are still running
        dependencies:
        - none
        output arguments:
        Context manager without value; raises TimeoutError if the gate
        could not be closed in time, and RuntimeError if the thread is
        itself inside a unit of work
        """
        if getattr(self._local, "depth", 0):
            raise RuntimeError("Maintenance cannot run in a unit of work.")
        with self._condition:
            if not self._condition.wait_for(
                lambda: self._owner is None, timeout
            ):
                raise TimeoutError("Another maintenance task is running.")
            self._owner = threading.get_ident()
            if not self._condition.wait_for(
                lambda: self._inside == 0, timeout
            ):
                self._owner = None
                self._condition.notify_all()
                raise TimeoutError("Units of work are still running.")
        try:
            yield
        finally:
            with self._condition:
                self._owner = None
                self._condition.notify_all()
