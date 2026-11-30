"""
Optimistic locking of persistent entries (AE-05, GR-08).

Every versioned entry carries a version counter. A form remembers the
version it was opened with; on saving, the service compares it with the
current version (Optimistic Offline Lock, Fowler, 2003). In addition,
SQLAlchemy checks the version in every UPDATE statement, so a lost
update is also detected if a service misses the explicit check.
"""

from typing import Any

from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from praxisrecall.domain.errors import ConcurrentModificationError


class VersionedMixin:
    """
    Mixin that adds a version counter to a persistent class.

    attributes:
    - version: number of the current version, starting with 1
    """

    version: Mapped[int] = mapped_column(nullable=False)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        """
        Let SQLAlchemy maintain and check the version counter.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        Mapper arguments of the persistent class (dict)
        """
        return {"version_id_col": cls.version}


def ensure_version(entry: VersionedMixin, expected_version: int) -> None:
    """
    Ensure that an entry was not changed since a form was opened.

    input arguments:
    - entry: current state of the versioned entry
    - expected_version: version the form was opened with
    dependencies:
    - none
    output arguments:
    none; raises ConcurrentModificationError if the versions differ
    """
    if entry.version != expected_version:
        raise ConcurrentModificationError()
