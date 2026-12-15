"""
Queue of the writing units of work of the application (NFA-25, AE-41).

SQLite lets only one transaction write at a time. A writer that finds
the database locked tries again after pauses that grow to a tenth of a
second (busy timeout). Whoever releases the lock and takes it again at
once, like the recall check in batches, therefore wins against writers
that are just pausing, and they can wait for seconds. The queue lets
the writing units of work of the process take their turn in the order
of their arrival: the one that leaves hands the turn straight to the
next in line. A thread that already has the turn may enter again, so
nested units of work never wait for each other. If the wait reaches
the busy timeout, the unit of work goes on without its turn and SQLite
decides as before.
"""

import threading
from collections import deque


class WriteQueue:
    """First come, first served for the writing units of work."""

    def __init__(self) -> None:
        """
        Create an empty queue.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self._mutex = threading.Lock()
        self._waiting: deque[threading.Event] = deque()
        self._taken = False
        self._local = threading.local()

    def enter(self, timeout: float) -> bool:
        """
        Wait for the turn of the calling thread.

        input arguments:
        - timeout: longest wait in seconds
        dependencies:
        - none
        output arguments:
        True if the thread has the turn and must call leave(), False if
        the wait ran out (bool)
        """
        depth = getattr(self._local, "depth", 0)
        if depth:
            self._local.depth = depth + 1
            return True
        with self._mutex:
            if not self._taken:
                self._taken = True
                self._local.depth = 1
                return True
            turn = threading.Event()
            self._waiting.append(turn)
        if not turn.wait(timeout):
            with self._mutex:
                if not turn.is_set():
                    self._waiting.remove(turn)
                    return False
        self._local.depth = 1
        return True

    def leave(self) -> None:
        """
        Give up the turn; the next thread in line gets it at once.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self._local.depth -= 1
        if self._local.depth:
            return
        with self._mutex:
            if self._waiting:
                self._waiting.popleft().set()
            else:
                self._taken = False
