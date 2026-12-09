"""
Recently opened records and recently changed objects (Ä-33, AE-35).

The navigation names the records a person opened last, so that she
can return to them with one click, as the mock-ups of the
specification show (D04, D08, D09). The list is read from her own
entries in the access protocol, which records every opening of a
record anyway (NFA-03); no further data about her work arise.

The administration has no access to records. Its recurring objects
are recall rules and user accounts, so its navigation names those it
changed last, read from its own entries in the change history.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select

from praxisrecall.domain.audit import RECORD_VIEWS
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    AccessLogEntry,
    ChangeRecord,
    Patient,
    RecallRule,
    UserAccount,
)
from praxisrecall.services.rule_service import ENTITY_RULE
from praxisrecall.services.user_admin_service import (
    ENTITY_TYPE as ENTITY_ACCOUNT,
)

__all__ = [
    "ENTITY_ACCOUNT",
    "ENTITY_RULE",
    "RECENT_LIMIT",
    "RecentObject",
    "RecentRecord",
    "RecentService",
    "first_distinct",
]

#: Number of entries in the navigation, as in the mock-ups.
RECENT_LIMIT = 3
#: Newest entries read to find them. Somebody who opens the same few
#: records more often than this in a row sees fewer entries.
_SCAN_LIMIT = 200


@dataclass(frozen=True)
class RecentRecord:
    """
    Record in the list "Zuletzt geöffnet".

    attributes:
    - patient_id: primary key of the patient
    - name: "Nachname, Vorname" as in the mock-ups
    - birth_date: date of birth, to tell persons of the same name apart
    """

    patient_id: int
    name: str
    birth_date: date


@dataclass(frozen=True)
class RecentObject:
    """
    Recall rule or user account in the list "Zuletzt bearbeitet".

    attributes:
    - kind: ENTITY_RULE or ENTITY_ACCOUNT
    - object_id: primary key of the rule or account
    - label: e.g. "RR-03 Tetanus-Auffrischimpfung" or "Konto Laura Weber"
    - detail: kind of object or role of the account, e.g. "MFA"
    """

    kind: str
    object_id: int
    label: str
    detail: str


def first_distinct(values: Iterable, limit: int) -> list:
    """
    Return the first different values in their order.

    input arguments:
    - values: values, newest first
    - limit: largest number of values to return
    dependencies:
    - none
    output arguments:
    Up to limit values without repetition (list)
    """
    found: list = []
    for value in values:
        if value not in found:
            found.append(value)
            if len(found) == limit:
                break
    return found


class RecentService:
    """Lists for the navigation (Ä-33)."""

    def __init__(self, database: Database) -> None:
        """
        Create the service.

        input arguments:
        - database: practice database
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database

    def records(self, user_id: int) -> list[RecentRecord]:
        """
        Find the records a person opened last.

        input arguments:
        - user_id: logged-in person
        dependencies:
        - access protocol (RECORD_VIEWS), first_distinct
        output arguments:
        Up to RECENT_LIMIT records, the latest first (list)
        """
        with self._database.unit_of_work() as uow:
            opened = uow.session.scalars(
                select(AccessLogEntry.patient_id)
                .where(
                    AccessLogEntry.user_id == user_id,
                    AccessLogEntry.patient_id.is_not(None),
                    AccessLogEntry.action.in_(RECORD_VIEWS),
                )
                .order_by(AccessLogEntry.id.desc())
                .limit(_SCAN_LIMIT)
            )
            ids = first_distinct(opened, RECENT_LIMIT)
            patients = {
                patient.id: patient
                for patient in uow.session.scalars(
                    select(Patient).where(Patient.id.in_(ids))
                )
            }
            return [
                RecentRecord(
                    patient_id=key,
                    name=f"{patients[key].last_name}, "
                    f"{patients[key].first_name}",
                    birth_date=patients[key].birth_date,
                )
                for key in ids
                if key in patients
            ]

    def changes(
        self, user_id: int, kinds: Iterable[str]
    ) -> list[RecentObject]:
        """
        Find the recall rules and accounts a person changed last.

        input arguments:
        - user_id: logged-in person
        - kinds: kinds of objects she may administer, ENTITY_RULE and
          ENTITY_ACCOUNT
        dependencies:
        - change history, first_distinct
        output arguments:
        Up to RECENT_LIMIT objects, the latest first (list)
        """
        kinds = tuple(kinds)
        if not kinds:
            return []
        with self._database.unit_of_work() as uow:
            changed = uow.session.execute(
                select(ChangeRecord.entity_type, ChangeRecord.entity_id)
                .where(
                    ChangeRecord.user_id == user_id,
                    ChangeRecord.entity_type.in_(kinds),
                )
                .order_by(ChangeRecord.id.desc())
                .limit(_SCAN_LIMIT)
            )
            keys = first_distinct(
                ((kind, key) for kind, key in changed), RECENT_LIMIT
            )
            found = {}
            rule_ids = [key for kind, key in keys if kind == ENTITY_RULE]
            for rule in uow.session.scalars(
                select(RecallRule).where(RecallRule.id.in_(rule_ids))
            ):
                found[ENTITY_RULE, rule.id] = (
                    f"{rule.key} {rule.name}",
                    "Recall-Regel",
                )
            account_ids = [key for kind, key in keys if kind == ENTITY_ACCOUNT]
            for account in uow.session.scalars(
                select(UserAccount).where(UserAccount.id.in_(account_ids))
            ):
                found[ENTITY_ACCOUNT, account.id] = (
                    f"Konto {account.display_name}",
                    account.role.label,
                )
            return [
                RecentObject(kind, key, *found[kind, key])
                for kind, key in keys
                if (kind, key) in found
            ]
