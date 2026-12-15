"""
Overview of due measures and recall data of the web layer (US-14).

Opening the overview of due measures (D09) starts the recall check for
all persons (specification 3.1) and lists the hints by category. The
check runs in batches of persons, each in a writing unit of work of its
own: between two batches other workstations get the write lock of the
database, so that opening a record waits for one batch at most and not
for the whole check (NFA-25, AE-41). Workstations that open the
overview while a check is running wait for it instead of starting
another one; changes to a record are checked for its person when they
are saved anyway. The hints are then read without the write lock.
The navigation and the start page show numbers from the stored hints
without a check of their own, so that every page stays fast (GR-28,
NFA-15).
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.recall import LEAD_DAYS, DueFilter, HintStatus
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import Patient, RecallHint
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.recall_check import (
    BookingHint,
    CheckResult,
    HintView,
    booking_hint,
    hint_views,
    overdue_count,
    run_check,
)
from praxisrecall.services.record_base import RecordServiceBase

#: Hints per page of the overview of due measures.
PAGE_SIZE = 50
#: Persons per batch of the recall check of the overview (NFA-25, AE-41).
CHECK_BATCH = 500


@dataclass(frozen=True)
class DueCategory:
    """
    Category of the filter bar of D09 with its number of hints.

    attributes:
    - filter: category
    - count: number of hints in the category
    """

    filter: DueFilter
    count: int


@dataclass(frozen=True)
class DueList:
    """
    Overview of due measures (D09).

    attributes:
    - checked_at: local point in time of the recall check
    - active_rules: number of active rules
    - lead_days: days within which a measure counts as due
    - category: selected category
    - categories: all categories with their numbers of hints
    - hints: hints of the selected category on this page
    - page, pages: number of the page and of all pages
    - total: number of hints in the selected category
    """

    checked_at: datetime
    active_rules: int
    lead_days: int
    category: DueFilter
    categories: list[DueCategory]
    hints: list[HintView]
    page: int
    pages: int
    total: int

    @property
    def first(self) -> int:
        """Return the position of the first hint on the page."""
        return (self.page - 1) * PAGE_SIZE + 1 if self.total else 0

    @property
    def last(self) -> int:
        """Return the position of the last hint on the page."""
        return min(self.page * PAGE_SIZE, self.total)


class _Flight:
    """
    Recall check of all persons that is running (NFA-25, AE-41).

    attributes:
    - done: set when the check has ended
    - result: summary of the check, or None if it failed
    """

    def __init__(self) -> None:
        """Start an unfinished check."""
        self.done = threading.Event()
        self.result: CheckResult | None = None


class RecallService(RecordServiceBase):
    """Use cases of the overview of due measures (D09, US-14, US-15)."""

    def __init__(
        self, database: Database, clock: Callable[[], datetime] = utc_now
    ) -> None:
        """
        Create the service without a running check.

        input arguments:
        - database: practice database
        - clock: function that returns the current time in UTC
        dependencies:
        - RecordServiceBase
        output arguments:
        none
        """
        super().__init__(database, clock)
        self._flight_lock = threading.Lock()
        self._flight: _Flight | None = None

    def check_all(self, today: date, now: datetime) -> CheckResult:
        """
        Run the recall check for all persons, once at a time (AE-41).

        If a check is already running, the call waits for it and takes
        its result; if that check failed, the call runs one of its own.

        input arguments:
        - today: reference day (local)
        - now: current point in time (UTC)
        dependencies:
        - _check_batches
        output arguments:
        Summary of the check (CheckResult)
        """
        with self._flight_lock:
            flight = self._flight
            leading = flight is None
            if leading:
                flight = self._flight = _Flight()
        if not leading:
            flight.done.wait()
            if flight.result is not None:
                return flight.result
            return self._check_batches(today, now)
        try:
            flight.result = self._check_batches(today, now)
            return flight.result
        finally:
            with self._flight_lock:
                self._flight = None
            flight.done.set()

    def _check_batches(self, today: date, now: datetime) -> CheckResult:
        """
        Run the recall check for all persons in batches (NFA-25, AE-41).

        Every batch is a writing unit of work of its own. A batch checks
        complete persons, so their hints stay consistent (GR-33); the
        write lock is free between two batches. Persons added during
        the check were checked when they were saved.

        input arguments:
        - today: reference day (local)
        - now: current point in time (UTC)
        dependencies:
        - run_check, CHECK_BATCH
        output arguments:
        Summary of the check (CheckResult)
        """
        with self._database.unit_of_work() as uow:
            persons = list(
                uow.session.scalars(select(Patient.id).order_by(Patient.id))
            )
        batches = [
            persons[start : start + CHECK_BATCH]
            for start in range(0, len(persons), CHECK_BATCH)
        ]
        result = None
        for batch in batches or [[]]:
            with self._database.unit_of_work(write=True) as uow:
                result = run_check(uow.session, today, now, batch)
        return result

    def due_list(
        self, user_id: int, category: DueFilter, page: int = 1
    ) -> DueList:
        """
        Run the recall check and list the hints of a category (D09).

        input arguments:
        - user_id: person opening the overview
        - category: selected category of the filter bar
        - page: number of the page, starting with 1
        dependencies:
        - check_all, hint_views, add_access_entry
        output arguments:
        Overview of due measures (DueList)
        """
        today, now = self.today(), self._clock()
        result = self.check_all(today, now)
        with self._database.unit_of_work(write=True) as uow:
            add_access_entry(
                uow.session, user_id, AccessAction.VIEWED_DUE_LIST, now
            )
        with self._database.unit_of_work() as uow:
            hints = hint_views(uow.session, today)
        categories = [
            DueCategory(
                item,
                sum(
                    item.matches(hint.kind, hint.status, hint.due_on, today)
                    for hint in hints
                ),
            )
            for item in DueFilter
        ]
        selected = [
            hint
            for hint in hints
            if category.matches(hint.kind, hint.status, hint.due_on, today)
        ]
        pages = max(1, -(-len(selected) // PAGE_SIZE))
        page = min(max(1, page), pages)
        return DueList(
            checked_at=to_local(result.checked_at).replace(tzinfo=None),
            active_rules=result.active_rules,
            lead_days=LEAD_DAYS,
            category=category,
            categories=categories,
            hints=selected[(page - 1) * PAGE_SIZE : page * PAGE_SIZE],
            page=page,
            pages=pages,
            total=len(selected),
        )

    def overdue_count(self) -> int:
        """
        Count the open overdue hints for the navigation (GR-28).

        input arguments:
        - none
        dependencies:
        - overdue_count
        output arguments:
        Number of open overdue hints (int)
        """
        with self._database.unit_of_work() as uow:
            return overdue_count(uow.session)

    def counts(self) -> dict[DueFilter, int]:
        """
        Count the stored hints per category for the start page (D02).

        input arguments:
        - none
        dependencies:
        - DueFilter.matches
        output arguments:
        Number of hints per category (dict)
        """
        today = self.today()
        with self._database.unit_of_work() as uow:
            rows = uow.session.execute(
                select(
                    RecallHint.kind, RecallHint.status, RecallHint.due_on
                ).where(RecallHint.status != HintStatus.CLOSED)
            ).all()
        return {
            item: sum(item.matches(*row, today) for row in rows)
            for item in DueFilter
        }

    def booking_hint(self, hint_id: int) -> BookingHint | None:
        """
        Load the hint an appointment is booked from (D08, US-15).

        input arguments:
        - hint_id: primary key of the hint
        dependencies:
        - booking_hint
        output arguments:
        The hint, or None if no appointment can be booked from it
        """
        with self._database.unit_of_work() as uow:
            return booking_hint(uow.session, hint_id)
