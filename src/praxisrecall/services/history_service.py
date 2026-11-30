"""
Generic change history (GR-07, NFA-04).

Services record every creation and change of a tracked entry in the
same unit of work as the change itself, so that both are saved or
discarded together.
"""

import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from praxisrecall.persistence.models import ChangeRecord


def _to_json(content: dict[str, Any]) -> str:
    """
    Serialize the content of an entry for the history.

    input arguments:
    - content: content as dictionary of JSON-compatible values
    dependencies:
    - none
    output arguments:
    JSON text with sorted keys (str)
    """
    return json.dumps(content, ensure_ascii=False, sort_keys=True)


def record_change(
    session: Session,
    user_id: int,
    entity_type: str,
    entity_id: int,
    old: dict[str, Any] | None,
    new: dict[str, Any],
    changed_at: datetime,
) -> None:
    """
    Add an entry to the change history of the running unit of work.

    input arguments:
    - session: session of the running writing unit of work
    - user_id: user account that made the change
    - entity_type: kind of the changed entry
    - entity_id: primary key of the changed entry
    - old: content before the change, or None at creation
    - new: content after the change
    - changed_at: point in time of the change (UTC)
    dependencies:
    - ChangeRecord
    output arguments:
    none
    """
    session.add(
        ChangeRecord(
            changed_at=changed_at,
            user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            old_content=None if old is None else _to_json(old),
            new_content=_to_json(new),
        )
    )
