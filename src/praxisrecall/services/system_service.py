"""
Technical information about the installation.

The service counts the starts of the application and provides the data
for the status page. The status page shows where PraxisRecall stores
its data, which supports the delivery test (R03, R12, NFA-24).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from praxisrecall import __version__
from praxisrecall.config import Settings, is_frozen, program_dir
from praxisrecall.domain.clock import utc_now
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import SCHEMA_VERSION, SystemInfo

_SYSTEM_INFO_ID = 1


@dataclass(frozen=True)
class SystemStatus:
    """
    Technical information shown on the status page.

    attributes:
    - version: version of PraxisRecall
    - frozen: True if the program package is running
    - program_dir: folder of the running program
    - data_dir: data directory of the installation
    - database_path: path of the database file
    - schema_version: version of the database schema
    - start_count: number of starts so far
    - first_start_at: first start in UTC
    - last_start_at: latest start in UTC
    """

    version: str
    frozen: bool
    program_dir: Path
    data_dir: Path
    database_path: Path
    schema_version: int
    start_count: int
    first_start_at: datetime
    last_start_at: datetime


class SystemService:
    """Use cases for technical information about the installation."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        """
        Create the service.

        input arguments:
        - database: practice database
        - settings: settings of the application
        - clock: function that returns the current time in UTC
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database
        self._settings = settings
        self._clock = clock

    def register_start(self) -> bool:
        """
        Count a start of the application.

        On the first start the system information is created.

        input arguments:
        - none
        dependencies:
        - Database.unit_of_work
        output arguments:
        True on the first start of the installation, otherwise False
        """
        now = self._clock()
        with self._database.unit_of_work(write=True) as uow:
            info = uow.session.get(SystemInfo, _SYSTEM_INFO_ID)
            if info is None:
                uow.session.add(
                    SystemInfo(
                        id=_SYSTEM_INFO_ID,
                        schema_version=SCHEMA_VERSION,
                        first_start_at=now,
                        last_start_at=now,
                        start_count=1,
                    )
                )
                return True
            info.start_count += 1
            info.last_start_at = now
            # New tables are created on start; record the update.
            info.schema_version = max(info.schema_version, SCHEMA_VERSION)
            return False

    def status(self) -> SystemStatus:
        """
        Collect the technical information for the status page.

        input arguments:
        - none
        dependencies:
        - Database.unit_of_work, register_start (must have run before)
        output arguments:
        The current status of the installation (SystemStatus)
        """
        with self._database.unit_of_work() as uow:
            info = uow.session.get(SystemInfo, _SYSTEM_INFO_ID)
        if info is None:
            raise RuntimeError("Die Systeminformationen fehlen.")
        return SystemStatus(
            version=__version__,
            frozen=is_frozen(),
            program_dir=program_dir(),
            data_dir=self._settings.data_dir,
            database_path=self._database.path,
            schema_version=info.schema_version,
            start_count=info.start_count,
            first_start_at=info.first_start_at,
            last_start_at=info.last_start_at,
        )
