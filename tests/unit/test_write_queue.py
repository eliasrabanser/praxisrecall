"""Tests of the queue of writing units of work (NFA-25, AE-41)."""

import threading
import time

from praxisrecall.persistence.write_queue import WriteQueue

#: Waiting time in which a blocked thread must not get ahead.
PAUSE = 0.2
#: Upper limit for every wait, so that a fault cannot hang the tests.
LIMIT = 5


def run(target, *args) -> threading.Thread:
    """Start a function in a thread of its own."""
    thread = threading.Thread(target=target, args=args, daemon=True)
    thread.start()
    return thread


def wait_for_queue(queue: WriteQueue, length: int) -> None:
    """Wait until the given number of threads waits for its turn."""
    deadline = time.monotonic() + LIMIT
    while len(queue._waiting) < length and time.monotonic() < deadline:
        time.sleep(0.01)
    assert len(queue._waiting) == length


def test_writers_take_turns_in_order_of_arrival():
    """Waiting threads get the turn first come, first served."""
    queue = WriteQueue()
    order = []
    assert queue.enter(LIMIT)

    def write(name):
        assert queue.enter(LIMIT)
        order.append(name)
        queue.leave()

    threads = []
    for number, name in enumerate(("erste", "zweite", "dritte"), start=1):
        threads.append(run(write, name))
        wait_for_queue(queue, number)
    queue.leave()
    for thread in threads:
        thread.join(LIMIT)
    assert order == ["erste", "zweite", "dritte"]


def test_leaving_hands_the_turn_to_the_next():
    """Who leaves and enters again at once queues behind the waiting."""
    queue = WriteQueue()
    order = []
    assert queue.enter(LIMIT)

    def write():
        assert queue.enter(LIMIT)
        order.append("wartend")
        time.sleep(PAUSE)
        queue.leave()

    waiting = run(write)
    wait_for_queue(queue, 1)
    queue.leave()
    assert queue.enter(LIMIT)
    order.append("erneut")
    queue.leave()
    waiting.join(LIMIT)
    assert order == ["wartend", "erneut"]


def test_a_thread_with_the_turn_enters_again():
    """Nested units of work of one thread never wait for each other."""
    queue = WriteQueue()
    assert queue.enter(LIMIT)
    assert queue.enter(0)
    queue.leave()
    other = []
    thread = run(lambda: other.append(queue.enter(0)))
    thread.join(LIMIT)
    assert other == [False]
    queue.leave()
    thread = run(lambda: other.append(queue.enter(0)))
    thread.join(LIMIT)
    assert other == [False, True]


def test_waiting_runs_out_and_leaves_the_queue():
    """After the time limit the thread goes on without its turn."""
    queue = WriteQueue()
    assert queue.enter(LIMIT)
    result = []
    thread = run(lambda: result.append(queue.enter(PAUSE)))
    thread.join(LIMIT)
    assert result == [False]
    assert len(queue._waiting) == 0
    queue.leave()
    assert queue.enter(0)
    queue.leave()
