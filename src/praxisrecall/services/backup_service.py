"""
Data backup and restore (D14, NFA-17, AE-33).

The administration chooses a backup folder, preferably on another drive
such as a USB hard disk or a network drive. PraxisRecall copies the
database consistently into a staging file of the data directory, checks
the copy and writes it to the folder as a plain file. A restore works
the other way round: the backup is copied into the data directory and
checked before it replaces the data. SQLite thus never works on the
backup medium, whose locks are unreliable on network drives.

Before a restore the current state is saved in the backup folder, so a
restore can be undone with the same dialog. The gate of the database
keeps every unit of work out from that backup until the restored data
are ready, so no change gets lost in between.
"""

import contextlib
import logging
import os
import shutil
import sqlite3
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

from praxisrecall.config import Settings
from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.backups import (
    BackupContents,
    BackupKind,
    RestoreFailedError,
    backup_name,
    parse_backup_name,
)
from praxisrecall.domain.clock import to_local, utc_now
from praxisrecall.domain.errors import (
    DomainError,
    NotFoundError,
    ValidationError,
)
from praxisrecall.persistence.backup import inspect_backup
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    SCHEMA_VERSION,
    Patient,
    SystemInfo,
    UserAccount,
)
from praxisrecall.services.audit_service import add_access_entry

logger = logging.getLogger(__name__)

FOLDER_FIELD = "folder"
MAX_FOLDER_LENGTH = 500
_COPY_CHUNK_BYTES = 1024 * 1024
_STAGING_PREFIX = "sicherung-"
_STAGING_SUFFIX = ".tmp"
_PARTIAL_SUFFIX = ".part"

MSG_FOLDER_REQUIRED = "Bitte einen Sicherungsordner angeben."
MSG_FOLDER_ABSOLUTE = (
    "Bitte den vollständigen Pfad angeben, z. B. E:\\PraxisRecall-Sicherung."
)
MSG_FOLDER_LENGTH = f"Bitte höchstens {MAX_FOLDER_LENGTH} Zeichen eingeben."
MSG_FOLDER_UNREACHABLE = (
    "Der Ordner ist nicht erreichbar. Bitte prüfen, ob das Laufwerk "
    "angeschlossen ist und der Pfad stimmt."
)
MSG_NO_FOLDER = "Bitte zuerst einen Sicherungsordner festlegen."
MSG_BACKUP_NOT_FOUND = "Die Sicherung liegt nicht im Sicherungsordner."
MSG_SNAPSHOT_FAILED = (
    "Die Datenbank konnte nicht fehlerfrei kopiert werden. Bitte erneut "
    "versuchen und bei wiederholtem Fehler das technische Protokoll prüfen."
)
MSG_WRITE_FAILED = (
    "Die Sicherung konnte nicht in den Ordner geschrieben werden. Bitte "
    "prüfen, ob das Laufwerk angeschlossen ist und genug Platz bietet."
)
MSG_READ_FAILED = (
    "Die Sicherung konnte nicht gelesen werden. Bitte prüfen, ob das "
    "Laufwerk angeschlossen ist."
)
MSG_SAFETY_FAILED = (
    "Der aktuelle Stand konnte nicht gesichert werden. Die "
    "Wiederherstellung wurde deshalb nicht gestartet; die Daten sind "
    "unverändert."
)
MSG_BUSY = (
    "PraxisRecall ist gerade mit einer anderen Aufgabe beschäftigt. Bitte "
    "die Wiederherstellung in einem Moment erneut starten."
)


@dataclass(frozen=True)
class BackupFile:
    """
    Backup in the backup folder.

    attributes:
    - name: file name
    - created_at: local time of the creation, without time zone
    - number: 1, or 2 and more for further backups in the same second
    - kind: occasion of the backup
    - size: size of the file in bytes
    """

    name: str
    created_at: datetime
    number: int
    kind: BackupKind
    size: int


@dataclass(frozen=True)
class BackupOverview:
    """
    Content of the dialog D14.

    attributes:
    - folder: chosen backup folder, or None
    - reachable: True if the folder could be read
    - same_drive: True if the folder lies on the drive of the data
      directory, so that a failure of the drive would hit both
    - backups: backups in the folder, newest first
    """

    folder: Path | None
    reachable: bool
    same_drive: bool
    backups: list[BackupFile]


@dataclass(frozen=True)
class BackupDetails:
    """
    Backup chosen for a restore, as shown before the confirmation.

    attributes:
    - file: the backup
    - contents: its key figures, or None if it cannot be restored
    - current: key figures of the current data
    - problem: German reason why it cannot be restored, or None
    """

    file: BackupFile
    contents: BackupContents | None
    current: BackupContents
    problem: str | None = None


@dataclass(frozen=True)
class RestoreResult:
    """
    Outcome of a restore.

    attributes:
    - restored: the restored backup
    - safety: backup of the state before the restore
    """

    restored: BackupFile
    safety: BackupFile


def same_drive(folder: Path, data_dir: Path) -> bool:
    """
    Check whether two folders lie on the same drive.

    input arguments:
    - folder: backup folder
    - data_dir: data directory of PraxisRecall
    dependencies:
    - os.stat (device of the file system, volume on Windows)
    output arguments:
    True if both lie on the same device; False if they differ or a
    folder cannot be read
    """
    try:
        return os.stat(folder).st_dev == os.stat(data_dir).st_dev
    except OSError:
        return False


def folder_from_text(text: str) -> Path:
    """
    Read the backup folder from the input of the dialog.

    Quotation marks, as added by "Als Pfad kopieren" of the Windows
    explorer, are removed.

    input arguments:
    - text: entered path
    dependencies:
    - none
    output arguments:
    The folder (Path); raises ValidationError for the field "folder"
    """
    cleaned = text.strip().strip('"').strip()
    if not cleaned:
        raise ValidationError({FOLDER_FIELD: MSG_FOLDER_REQUIRED})
    if len(cleaned) > MAX_FOLDER_LENGTH:
        raise ValidationError({FOLDER_FIELD: MSG_FOLDER_LENGTH})
    folder = Path(cleaned)
    if not folder.is_absolute():
        raise ValidationError({FOLDER_FIELD: MSG_FOLDER_ABSOLUTE})
    return folder


def _remove(path: Path) -> None:
    """
    Delete a staging file if it exists.

    input arguments:
    - path: path of the file
    dependencies:
    - none
    output arguments:
    none; errors are ignored, a leftover file is replaced next time
    """
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


class BackupService:
    """Use cases of the dialog D14 (NFA-17)."""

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
        - settings: settings with the data directory
        - clock: function that returns the current time in UTC
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database
        self._settings = settings
        self._clock = clock
        # One backup or restore at a time, also from two browser tabs.
        self._lock = threading.Lock()

    def folder(self) -> Path | None:
        """
        Read the chosen backup folder.

        input arguments:
        - none
        dependencies:
        - Settings.backup_folder_path
        output arguments:
        The folder (Path), or None if none was chosen yet
        """
        try:
            text = self._settings.backup_folder_path.read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            return None
        return Path(text) if text else None

    def overview(self) -> BackupOverview:
        """
        Collect folder and backups for the dialog D14.

        input arguments:
        - none
        dependencies:
        - folder, same_drive, parse_backup_name
        output arguments:
        Content of the dialog (BackupOverview)
        """
        folder = self.folder()
        if folder is None:
            return BackupOverview(None, False, False, [])
        try:
            backups = self._backups_in(folder)
        except OSError:
            return BackupOverview(folder, False, False, [])
        return BackupOverview(
            folder,
            True,
            same_drive(folder, self._settings.data_dir),
            backups,
        )

    def choose_folder(self, text: str) -> Path:
        """
        Check the entered backup folder, create it if needed and keep it.

        input arguments:
        - text: entered path
        dependencies:
        - folder_from_text, Settings.backup_folder_path
        output arguments:
        The folder (Path); raises ValidationError for the field "folder"
        """
        folder = folder_from_text(text)
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise ValidationError(
                {FOLDER_FIELD: MSG_FOLDER_UNREACHABLE}
            ) from error
        if not folder.is_dir():
            raise ValidationError({FOLDER_FIELD: MSG_FOLDER_UNREACHABLE})
        self._settings.backup_folder_path.write_text(
            str(folder), encoding="utf-8"
        )
        return folder

    def create(self, user_id: int) -> BackupFile:
        """
        Write a backup of all data to the backup folder (NFA-17).

        The backup is recorded in the access protocol, because it copies
        all patient data.

        input arguments:
        - user_id: account of the administration
        dependencies:
        - _snapshot, _store, add_access_entry
        output arguments:
        The new backup (BackupFile); raises DomainError with the reason
        """
        folder = self._require_folder()
        with self._lock:
            staging = self._staging_file()
            try:
                self._snapshot(staging)
                backup = self._store(staging, folder, BackupKind.MANUAL)
            finally:
                _remove(staging)
        with self._database.unit_of_work(write=True) as uow:
            add_access_entry(
                uow.session,
                user_id,
                AccessAction.BACKUP_CREATED,
                self._clock(),
            )
        logger.info("Datensicherung erstellt: %s", folder / backup.name)
        return backup

    def details(self, name: str) -> BackupDetails:
        """
        Check a backup before the confirmation of a restore.

        input arguments:
        - name: file name of the backup in the backup folder
        dependencies:
        - _find, _fetch, inspect_backup
        output arguments:
        The backup with its key figures or the reason why it cannot be
        restored (BackupDetails); raises NotFoundError
        """
        folder = self._require_folder()
        backup = self._find(folder, name)
        current = self._current_contents()
        staging = self._staging_file()
        try:
            self._fetch(folder / name, staging)
            contents = inspect_backup(staging)
        except DomainError as error:
            return BackupDetails(backup, None, current, error.message)
        finally:
            _remove(staging)
        return BackupDetails(backup, contents, current)

    def restore(self, user_id: int, name: str) -> RestoreResult:
        """
        Replace all data with those of a backup (NFA-17, AE-33).

        The backup is checked first. While no other unit of work runs,
        the current state is saved in the backup folder, the data are
        replaced and, for a backup of an earlier version, brought to the
        current schema. If that fails, the saved state is put back.

        input arguments:
        - user_id: account of the administration
        - name: file name of the backup in the backup folder
        dependencies:
        - _fetch, inspect_backup, Database.exclusive, _save_state,
          _replace_data
        output arguments:
        The restored backup and the backup of the state before
        (RestoreResult); raises NotFoundError or DomainError with the
        reason, the data are unchanged then
        """
        folder = self._require_folder()
        backup = self._find(folder, name)
        with self._lock:
            incoming = self._staging_file()
            previous = self._staging_file()
            try:
                self._fetch(folder / name, incoming)
                inspect_backup(incoming)
                try:
                    with self._database.exclusive():
                        safety = self._save_state(previous, folder)
                        renamed = self._replace_data(
                            incoming, previous, user_id
                        )
                except TimeoutError as error:
                    raise DomainError(MSG_BUSY) from error
            finally:
                _remove(incoming)
                _remove(previous)
        for former, current in renamed:
            logger.info("Benutzername umgestellt: %s -> %s", former, current)
        logger.info(
            "Datensicherung wiederhergestellt: %s; Stand davor in %s",
            folder / backup.name,
            folder / safety.name,
        )
        return RestoreResult(restored=backup, safety=safety)

    def _require_folder(self) -> Path:
        """
        Return the chosen backup folder.

        input arguments:
        - none
        dependencies:
        - folder
        output arguments:
        The folder (Path); raises DomainError if none was chosen
        """
        folder = self.folder()
        if folder is None:
            raise DomainError(MSG_NO_FOLDER)
        return folder

    @staticmethod
    def _backups_in(folder: Path) -> list[BackupFile]:
        """
        List the backups in a folder; other files are ignored.

        input arguments:
        - folder: backup folder
        dependencies:
        - parse_backup_name
        output arguments:
        Backups, newest first (list); raises OSError if the folder
        cannot be read
        """
        backups = []
        for entry in folder.iterdir():
            parsed = parse_backup_name(entry.name)
            if parsed is None or not entry.is_file():
                continue
            backups.append(
                BackupFile(
                    name=entry.name,
                    created_at=parsed.created_at,
                    number=parsed.number,
                    kind=parsed.kind,
                    size=entry.stat().st_size,
                )
            )
        return sorted(
            backups,
            key=lambda backup: (backup.created_at, backup.number),
            reverse=True,
        )

    def _find(self, folder: Path, name: str) -> BackupFile:
        """
        Find a backup by its file name.

        input arguments:
        - folder: backup folder
        - name: file name; only names of backups are accepted, so the
          name cannot point outside the folder
        dependencies:
        - parse_backup_name
        output arguments:
        The backup (BackupFile); raises NotFoundError
        """
        parsed = parse_backup_name(name)
        path = folder / name
        try:
            if parsed is None or not path.is_file():
                raise NotFoundError(MSG_BACKUP_NOT_FOUND)
            size = path.stat().st_size
        except OSError as error:
            raise NotFoundError(MSG_BACKUP_NOT_FOUND) from error
        return BackupFile(
            name, parsed.created_at, parsed.number, parsed.kind, size
        )

    def _staging_file(self) -> Path:
        """
        Create an empty staging file in the data directory.

        input arguments:
        - none
        dependencies:
        - tempfile.mkstemp
        output arguments:
        Path of the new file
        """
        descriptor, name = tempfile.mkstemp(
            prefix=_STAGING_PREFIX,
            suffix=_STAGING_SUFFIX,
            dir=self._settings.data_dir,
        )
        os.close(descriptor)
        return Path(name)

    def _snapshot(self, staging: Path) -> None:
        """
        Copy the current data into a staging file and check the copy.

        input arguments:
        - staging: path of the staging file
        dependencies:
        - Database.backup_to, inspect_backup
        output arguments:
        none; raises DomainError if the copy fails or is faulty
        """
        try:
            self._database.backup_to(staging)
            inspect_backup(staging)
        except (DomainError, OSError, sqlite3.Error) as error:
            logger.exception("Kopie der Datenbank fehlgeschlagen")
            raise DomainError(MSG_SNAPSHOT_FAILED) from error

    def _store(
        self, staging: Path, folder: Path, kind: BackupKind
    ) -> BackupFile:
        """
        Write a checked copy to the backup folder under a new name.

        The file appears under its final name only when it is complete
        and written to the medium.

        input arguments:
        - staging: checked copy in the data directory
        - folder: backup folder
        - kind: occasion of the backup
        dependencies:
        - backup_name
        output arguments:
        The new backup (BackupFile); raises DomainError
        """
        created_at = to_local(self._clock()).replace(tzinfo=None)
        try:
            taken = {entry.name for entry in folder.iterdir()}
            name = backup_name(created_at, kind, taken)
            partial = folder / f"{name}{_PARTIAL_SUFFIX}"
            try:
                with staging.open("rb") as source, partial.open("wb") as copy:
                    shutil.copyfileobj(source, copy, _COPY_CHUNK_BYTES)
                    copy.flush()
                    os.fsync(copy.fileno())
                partial.replace(folder / name)
            except OSError:
                _remove(partial)
                raise
        except OSError as error:
            logger.exception("Schreiben der Sicherung fehlgeschlagen")
            raise DomainError(MSG_WRITE_FAILED) from error
        parsed = parse_backup_name(name)
        return BackupFile(
            name, created_at, parsed.number, kind, staging.stat().st_size
        )

    @staticmethod
    def _fetch(source: Path, staging: Path) -> None:
        """
        Copy a backup from the backup folder into a staging file.

        input arguments:
        - source: backup in the backup folder
        - staging: path of the staging file
        dependencies:
        - shutil.copyfile
        output arguments:
        none; raises DomainError if the backup cannot be read
        """
        try:
            shutil.copyfile(source, staging)
        except OSError as error:
            raise DomainError(MSG_READ_FAILED) from error

    def _save_state(self, staging: Path, folder: Path) -> BackupFile:
        """
        Save the current state before a restore.

        input arguments:
        - staging: path of the staging file; kept for an undo
        - folder: backup folder
        dependencies:
        - _snapshot, _store
        output arguments:
        The backup of the current state (BackupFile); raises
        DomainError, the restore must not start then
        """
        try:
            self._snapshot(staging)
            return self._store(staging, folder, BackupKind.BEFORE_RESTORE)
        except DomainError as error:
            raise DomainError(MSG_SAFETY_FAILED) from error

    def _replace_data(
        self, incoming: Path, previous: Path, user_id: int
    ) -> list[tuple[str, str]]:
        """
        Replace the data and prepare them for this version.

        Runs inside Database.exclusive(). The restore is recorded in the
        restored access protocol if the account exists there.

        input arguments:
        - incoming: checked copy of the backup
        - previous: copy of the state before, to undo a failed update
        - user_id: account of the administration
        dependencies:
        - Database.restore_from, create_schema, upgrade_schema
        output arguments:
        Pairs of former and new user names changed by the update
        (list); raises RestoreFailedError, the data are unchanged then
        """
        self._database.restore_from(incoming)
        try:
            self._database.create_schema()
            renamed = self._database.upgrade_schema()
            with self._database.unit_of_work(write=True) as uow:
                if uow.session.get(UserAccount, user_id) is not None:
                    add_access_entry(
                        uow.session,
                        user_id,
                        AccessAction.BACKUP_RESTORED,
                        self._clock(),
                    )
        except Exception as error:
            logger.exception("Anpassung der wiederhergestellten Daten")
            self._database.restore_from(previous)
            raise RestoreFailedError() from error
        return renamed

    def _current_contents(self) -> BackupContents:
        """
        Count the current data for the comparison before a restore.

        input arguments:
        - none
        dependencies:
        - Database.unit_of_work
        output arguments:
        Key figures of the current data (BackupContents)
        """
        with self._database.unit_of_work() as uow:
            version = uow.session.scalar(
                select(SystemInfo.schema_version).where(SystemInfo.id == 1)
            )
            patients = uow.session.scalar(select(func.count(Patient.id)))
            accounts = uow.session.scalar(select(func.count(UserAccount.id)))
        return BackupContents(
            schema_version=version or SCHEMA_VERSION,
            patients=patients or 0,
            accounts=accounts or 0,
        )
