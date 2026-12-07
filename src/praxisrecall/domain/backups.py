"""
Backups of the practice database (D14, NFA-17, AE-33).

A backup is a complete copy of the database in a file of its own. Its
name states when it was created, so that the administration recognises
the right state in the file explorer as well. Before a restore the
current state is saved in a backup marked "vor-wiederherstellung", so
that a restore can be undone with the same dialog.
"""

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from praxisrecall.domain.errors import DomainError

BACKUP_PREFIX = "praxisrecall-sicherung"
BACKUP_EXTENSION = ".db"
_BEFORE_RESTORE_MARK = "vor-wiederherstellung"
_TIME_FORMAT = "%Y-%m-%d-%H%M%S"
#: Only names of this form are listed and restored; the pattern admits
#: no path separators, so a name never leaves the backup folder.
_NAME_PATTERN = re.compile(
    rf"{BACKUP_PREFIX}-(?P<time>\d{{4}}-\d{{2}}-\d{{2}}-\d{{6}})"
    r"(?:-(?P<number>[2-9]|[1-9]\d+))?"
    rf"(?P<mark>-{_BEFORE_RESTORE_MARK})?\{BACKUP_EXTENSION}"
)

MSG_INVALID_BACKUP = (
    "Die Datei ist keine vollständige Sicherung von PraxisRecall und kann "
    "nicht wiederhergestellt werden."
)
MSG_DAMAGED_BACKUP = (
    "Die Sicherung ist beschädigt; die Integritätsprüfung ist "
    "fehlgeschlagen. Bitte eine andere Sicherung wählen."
)
MSG_NEWER_BACKUP = (
    "Die Sicherung stammt aus einer neueren Version von PraxisRecall "
    "(Datenbankschema {found}, diese Version: {current}). Bitte zuerst "
    "PraxisRecall aktualisieren."
)
MSG_NO_ADMINISTRATION = (
    "Die Sicherung enthält kein aktives Konto der Administration. Nach "
    "einer Wiederherstellung könnte niemand die Anwendung verwalten."
)
MSG_RESTORE_FAILED = (
    "Die Wiederherstellung ist fehlgeschlagen. Der bisherige Datenbestand "
    "ist unverändert."
)


class BackupKind(StrEnum):
    """Occasion of a backup; the label is shown in the dialog D14.

    A backup before a restore is always made automatically.
    """

    MANUAL = "manual"
    BEFORE_RESTORE = "before_restore"

    @property
    def label(self) -> str:
        """Return the German name of the occasion."""
        return _LABELS[self]


_LABELS = {
    BackupKind.MANUAL: "Manuell",
    BackupKind.BEFORE_RESTORE: "Vor Wiederherstellung",
}


class InvalidBackupError(DomainError):
    """A file cannot be restored because it is no complete backup."""

    default_message = MSG_INVALID_BACKUP


class RestoreFailedError(DomainError):
    """Restoring a backup failed; the previous data are kept."""

    default_message = MSG_RESTORE_FAILED


@dataclass(frozen=True)
class BackupName:
    """
    Information contained in the file name of a backup.

    attributes:
    - created_at: local time of the creation, without time zone
    - number: 1, or 2 and more for further backups in the same second
    - kind: occasion of the backup
    """

    created_at: datetime
    number: int
    kind: BackupKind


@dataclass(frozen=True)
class BackupContents:
    """
    Key figures of a database, shown before a restore.

    attributes:
    - schema_version: version of the database schema
    - patients: number of patient records
    - accounts: number of user accounts
    """

    schema_version: int
    patients: int
    accounts: int


def backup_name(
    created_at: datetime, kind: BackupKind, taken: Collection[str] = ()
) -> str:
    """
    Name the file of a new backup.

    input arguments:
    - created_at: local time of the creation
    - kind: occasion of the backup
    - taken: names of the files already in the backup folder
    dependencies:
    - none
    output arguments:
    File name such as "praxisrecall-sicherung-2026-12-07-143012.db"; a
    further backup in the same second gets the number 2 and so on
    """
    stem = f"{BACKUP_PREFIX}-{created_at.strftime(_TIME_FORMAT)}"
    mark = (
        f"-{_BEFORE_RESTORE_MARK}" if kind is BackupKind.BEFORE_RESTORE else ""
    )
    number = 1
    while True:
        counter = f"-{number}" if number > 1 else ""
        name = f"{stem}{counter}{mark}{BACKUP_EXTENSION}"
        if name not in taken:
            return name
        number += 1


def parse_backup_name(name: str) -> BackupName | None:
    """
    Read creation time and occasion from the file name of a backup.

    input arguments:
    - name: file name without folder
    dependencies:
    - none
    output arguments:
    The information of the name (BackupName), or None if the name is
    not the name of a backup
    """
    match = _NAME_PATTERN.fullmatch(name)
    if match is None:
        return None
    try:
        created_at = datetime.strptime(match["time"], _TIME_FORMAT)
    except ValueError:
        return None
    kind = BackupKind.BEFORE_RESTORE if match["mark"] else BackupKind.MANUAL
    return BackupName(created_at, int(match["number"] or 1), kind)
