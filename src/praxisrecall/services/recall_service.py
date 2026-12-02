"""
Overview of due measures and recall data of the web layer (US-14).

Opening the overview of due measures (D09) starts the recall check for
all persons (specification 3.1) and lists the hints by category. The
navigation and the start page show numbers from the stored hints
without a check of their own, so that every page stays fast (GR-28,
NFA-15).
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import to_local
from praxisrecall.domain.recall import LEAD_DAYS, DueFilter, HintStatus
from praxisrecall.persistence.models import RecallHint
from praxisrecall.services.audit_service import add_access_entry
from praxisrecall.services.recall_check import (
    BookingHint,
    HintView,
    booking_hint,
    hint_views,
    overdue_count,
    run_check,
)
from praxisrecall.services.record_base import RecordServiceBase

#: Hints per page of the overview of due measures.
PAGE_SIZE = 50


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


class RecallService(RecordServiceBase):
    """Use cases of the overview of due measures (D09, US-14, US-15)."""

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
        - run_check, hint_views, add_access_entry
        output arguments:
        Overview of due measures (DueList)
        """
        today, now = self.today(), self._clock()
        with self._database.unit_of_work(write=True) as uow:
            result = run_check(uow.session, today, now)
            add_access_entry(
                uow.session, user_id, AccessAction.VIEWED_DUE_LIST, now
            )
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
