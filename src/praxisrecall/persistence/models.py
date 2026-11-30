"""
Persistent classes of PraxisRecall.

The business objects of the specification (data model, chapter 2) are
added here iteration by iteration. The class SystemInfo holds technical
data of the installation.
"""

from datetime import datetime

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

#: Version of the database schema; increased with every schema change.
SCHEMA_VERSION = 1


class Base(DeclarativeBase):
    """Declarative base class of all persistent classes."""


class SystemInfo(Base):
    """
    Technical data of the installation (exactly one row).

    The schema version prepares later updates of the database. The
    start counter shows that the data survive restarts, crashes and
    updates of the program (NFA-24).

    attributes:
    - id: primary key, always 1
    - schema_version: version of the database schema
    - first_start_at: first start, i.e. creation of the database (UTC)
    - last_start_at: latest start (UTC)
    - start_count: number of starts so far
    """

    __tablename__ = "system_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    schema_version: Mapped[int]
    first_start_at: Mapped[datetime]
    last_start_at: Mapped[datetime]
    start_count: Mapped[int]
