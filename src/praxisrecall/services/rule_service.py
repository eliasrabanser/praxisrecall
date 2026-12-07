"""
Administration of the recall rules (D12, US-16, GR-24).

The administration creates and changes rules and activates or
deactivates them without a change of the program. Every change is
written to the change history (US-16 AK 4) and takes effect with the
recall check that runs right after saving (US-16 AK 3). The preview
counts the persons a rule affects; the administration sees numbers
only, never contents of records.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from praxisrecall.domain.appointments import AppointmentKind
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.errors import NotFoundError, ValidationError
from praxisrecall.domain.measures import suggestions
from praxisrecall.domain.patients import Sex
from praxisrecall.domain.recall import (
    STANDARD_RULES,
    Preview,
    RuleData,
    check_rule,
    preview,
)
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    ChangeRecord,
    RecallRule,
    UserAccount,
)
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.history_service import record_change
from praxisrecall.services.recall_check import load_facts, rule_data, run_check
from praxisrecall.services.record_base import snapshot

#: Kind of entry of recall rules in the change history.
ENTITY_RULE = "recall_rule"

#: German names of the fields of a rule in the change history.
RULE_FIELDS = {
    "name": "Bezeichnung",
    "measure_code": "Maßnahmen-Code",
    "min_age": "Alter ab",
    "max_age": "Alter bis",
    "sex": "Geschlecht",
    "icd10_prefix": "Diagnose (ICD-10-Präfix)",
    "interval_months": "Intervall in Monaten",
    "appointment_kind": "Terminart",
    "one_time": "Einmalige Maßnahme",
    "due_without_prior_event": "Ohne Vorereignis fällig",
    "active": "Regel aktiv",
}


@dataclass(frozen=True)
class FieldChange:
    """
    Changed field of a rule.

    attributes:
    - label: German name of the field
    - old: value before the change as text, "–" if empty
    - new: value after the change as text
    """

    label: str
    old: str
    new: str


@dataclass(frozen=True)
class RuleChange:
    """
    Entry of the change history of a rule (US-16 AK 4).

    attributes:
    - changed_at: local point in time of the change
    - user_name: name of the person who changed the rule
    - created: True for the creation of the rule
    - fields: changed fields; all fields at creation
    """

    changed_at: datetime
    user_name: str
    created: bool
    fields: list[FieldChange]


@dataclass(frozen=True)
class RuleView:
    """
    Recall rule as shown in the rule administration (D12).

    attributes:
    - id: primary key
    - key: identifier such as "RR-03"
    - data: content of the rule
    - version: version for the optimistic lock (GR-08)
    - changed_at: local point in time of the latest change, or None for
      a rule unchanged since delivery
    - changed_by: name of the person who changed it last, or None
    - changes: change history, newest first (only for a single rule)
    """

    id: int
    key: str
    data: RuleData
    version: int
    changed_at: datetime | None
    changed_by: str | None
    changes: list[RuleChange]


def _display(field: str, value) -> str:
    """
    Show a stored value of a rule as German text.

    input arguments:
    - field: name of the field
    - value: value as stored in the change history
    dependencies:
    - none
    output arguments:
    Text such as "ja", "Impfung" or "–" for empty values
    """
    if value is None or value == "":
        return "–"
    if isinstance(value, bool):
        return "ja" if value else "nein"
    if field == "sex":
        return Sex(value).label
    if field == "appointment_kind":
        return AppointmentKind(value).label
    return str(value)


def _field_changes(old: dict | None, new: dict) -> list[FieldChange]:
    """
    Compare two contents of a rule field by field.

    input arguments:
    - old: content before the change, or None at creation
    - new: content after the change
    dependencies:
    - _display
    output arguments:
    Changed fields in the order of the form (list)
    """
    return [
        FieldChange(
            label,
            _display(field, (old or {}).get(field)),
            _display(field, new.get(field)),
        )
        for field, label in RULE_FIELDS.items()
        if old is None or old.get(field) != new.get(field)
    ]


def rule_measure_names(session, active_only: bool = False) -> dict[str, str]:
    """
    Load the names that recall rules give their measure codes (Ä-27).

    A code that no standard measure has is named by its rule, so the
    administration introduces new measures without a new program
    version (AE-30). Of several rules with the same code, the oldest
    active rule names it, otherwise the oldest rule.

    input arguments:
    - session: session of the running unit of work
    - active_only: True to leave out the codes of deactivated rules
    dependencies:
    - none
    output arguments:
    Name of a rule per measure code (dict)
    """
    query = select(RecallRule.measure_code, RecallRule.name).order_by(
        RecallRule.active.desc(), RecallRule.id
    )
    if active_only:
        query = query.where(RecallRule.active.is_(True))
    names: dict[str, str] = {}
    for code, name in session.execute(query):
        names.setdefault(code, name)
    return names


class RuleService:
    """Use cases of the rule administration (D12, US-16)."""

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

    def ensure_standard_rules(self) -> bool:
        """
        Create the rules RR-01 to RR-05 if no rule exists yet (table 3).

        input arguments:
        - none
        dependencies:
        - STANDARD_RULES
        output arguments:
        True if the rules were created, otherwise False
        """
        with self._database.unit_of_work(write=True) as uow:
            if uow.session.scalar(select(func.count(RecallRule.id))):
                return False
            now = self._clock()
            for number, rule in enumerate(STANDARD_RULES, start=1):
                uow.session.add(
                    RecallRule(id=number, created_at=now, **vars(rule))
                )
            return True

    @staticmethod
    def _history(session, rule_ids: list[int]) -> dict[int, list[RuleChange]]:
        """
        Load the change history of rules, newest first.

        input arguments:
        - session: session of the running unit of work
        - rule_ids: primary keys of the rules
        dependencies:
        - _field_changes, to_local
        output arguments:
        Changes per rule (dict)
        """
        rows = session.execute(
            select(ChangeRecord, UserAccount.display_name)
            .join(UserAccount, ChangeRecord.user_id == UserAccount.id)
            .where(
                ChangeRecord.entity_type == ENTITY_RULE,
                ChangeRecord.entity_id.in_(rule_ids),
            )
            .order_by(ChangeRecord.changed_at.desc(), ChangeRecord.id.desc())
        )
        history: dict[int, list[RuleChange]] = {key: [] for key in rule_ids}
        for record, name in rows:
            old = (
                json.loads(record.old_content) if record.old_content else None
            )
            history[record.entity_id].append(
                RuleChange(
                    changed_at=to_local(record.changed_at).replace(
                        tzinfo=None
                    ),
                    user_name=name,
                    created=old is None,
                    fields=_field_changes(old, json.loads(record.new_content)),
                )
            )
        return history

    @staticmethod
    def _view(rule: RecallRule, changes: list[RuleChange]) -> RuleView:
        """
        Convert a stored rule into its view.

        input arguments:
        - rule: stored recall rule
        - changes: its change history, newest first
        dependencies:
        - rule_data
        output arguments:
        View of the rule (RuleView)
        """
        latest = changes[0] if changes else None
        return RuleView(
            id=rule.id,
            key=rule.key,
            data=rule_data(rule),
            version=rule.version,
            changed_at=latest.changed_at if latest else None,
            changed_by=latest.user_name if latest else None,
            changes=changes,
        )

    def rules(self) -> list[RuleView]:
        """
        List all recall rules in the order of their identifiers.

        input arguments:
        - none
        dependencies:
        - _history, _view
        output arguments:
        Views of the rules (list)
        """
        with self._database.unit_of_work() as uow:
            rules = list(
                uow.session.scalars(select(RecallRule).order_by(RecallRule.id))
            )
            history = self._history(uow.session, [rule.id for rule in rules])
            return [self._view(rule, history[rule.id]) for rule in rules]

    def rule(self, rule_id: int) -> RuleView:
        """
        Load one rule with its change history (D12).

        input arguments:
        - rule_id: primary key of the rule
        dependencies:
        - _history, _view
        output arguments:
        View of the rule; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            rule = uow.session.get(RecallRule, rule_id)
            if rule is None:
                raise NotFoundError()
            return self._view(
                rule, self._history(uow.session, [rule.id])[rule.id]
            )

    def code_suggestions(self) -> list[tuple[str, str]]:
        """
        List the measure codes offered in the form of a rule (Ä-27).

        input arguments:
        - none
        dependencies:
        - rule_measure_names, suggestions
        output arguments:
        Standard measures and codes of active rules with their names,
        ordered by code (list of pairs)
        """
        with self._database.unit_of_work() as uow:
            names = rule_measure_names(uow.session, active_only=True)
        return sorted(suggestions(None, names))

    def preview(self, data: RuleData) -> Preview:
        """
        Count the persons a rule would affect (D12, "Auswirkung").

        input arguments:
        - data: content of the rule as entered or stored
        dependencies:
        - load_facts, preview
        output arguments:
        Numbers of persons (Preview)
        """
        today = to_local(self._clock()).date()
        with self._database.unit_of_work() as uow:
            facts = load_facts(uow.session)
        return preview(data, facts.values(), today)

    @staticmethod
    def checked(entered: dict[str, str]) -> RuleData:
        """
        Check a rule as entered (GR-24, table 6).

        input arguments:
        - entered: form values of D12
        dependencies:
        - check_rule
        output arguments:
        Checked content; raises ValidationError
        """
        data, errors = check_rule(entered)
        if errors:
            raise ValidationError(errors)
        return data

    def _after_change(self, session, user_id, rule, before) -> None:
        """
        Record a change of a rule and let it take effect (US-16 AK 3, 4).

        input arguments:
        - session: session of the running writing unit of work
        - user_id: person who changed the rule
        - rule: created or changed rule (already flushed)
        - before: content before the change, or None at creation
        dependencies:
        - record_change, snapshot, run_check
        output arguments:
        none
        """
        now = self._clock()
        record_change(
            session, user_id, ENTITY_RULE, rule.id, before, snapshot(rule), now
        )
        run_check(session, to_local(now).date(), now)

    def create(self, user_id: int, entered: dict[str, str]) -> int:
        """
        Create a recall rule (US-16 AK 1).

        input arguments:
        - user_id: person creating the rule
        - entered: form values of D12
        dependencies:
        - checked, _after_change
        output arguments:
        Primary key of the new rule; raises ValidationError
        """
        data = self.checked(entered)
        with self._database.unit_of_work(write=True) as uow:
            rule = RecallRule(created_at=self._clock(), **vars(data))
            uow.session.add(rule)
            uow.session.flush()
            self._after_change(uow.session, user_id, rule, None)
            return rule.id

    def update(
        self,
        user_id: int,
        rule_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> bool:
        """
        Change, activate or deactivate a recall rule (US-16 AK 2 to 4).

        input arguments:
        - user_id: person changing the rule
        - rule_id: primary key of the rule
        - expected_version: version the form was opened with (GR-08)
        - entered: form values of D12
        dependencies:
        - checked, ensure_version, snapshot, _after_change
        output arguments:
        True if something changed; raises NotFoundError,
        ConcurrentModificationError or ValidationError
        """
        data = self.checked(entered)
        with self._database.unit_of_work(write=True) as uow:
            rule = uow.session.get(RecallRule, rule_id)
            if rule is None:
                raise NotFoundError()
            ensure_version(rule, expected_version)
            before = snapshot(rule)
            for name, value in vars(data).items():
                setattr(rule, name, value)
            if snapshot(rule) == before:
                return False
            uow.session.flush()
            self._after_change(uow.session, user_id, rule, before)
            return True
