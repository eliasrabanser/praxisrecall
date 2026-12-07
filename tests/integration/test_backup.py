"""Tests of data backup and restore (NFA-17, D14, AE-33).

Together they form the test case "Sicherung und Wiederherstellung" of
the requirement NFA-17: a backup is a complete, self-contained copy of
the database, and a restore brings back exactly that state.
"""

import sqlite3
import threading

import pytest
from sqlalchemy import select

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.backups import (
    MSG_DAMAGED_BACKUP,
    MSG_INVALID_BACKUP,
    MSG_NO_ADMINISTRATION,
    BackupKind,
)
from praxisrecall.domain.errors import DomainError
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    SCHEMA_VERSION,
    AccessLogEntry,
    Patient,
    SystemInfo,
    UserAccount,
)
from praxisrecall.services import backup_service
from praxisrecall.services.backup_service import (
    MSG_BUSY,
    MSG_FOLDER_ABSOLUTE,
    MSG_FOLDER_REQUIRED,
    MSG_FOLDER_UNREACHABLE,
    MSG_NO_FOLDER,
    MSG_SAFETY_FAILED,
    MSG_WRITE_FAILED,
    BackupService,
)
from praxisrecall.services.passwords import shared_hash
from praxisrecall.web.access import MSG_SESSION_RESTORED
from praxisrecall.web.backup import MSG_CONFIRM
from tests.conftest import WebSession

PAGE = "/verwaltung/datensicherung"
CONFIRM = f"{PAGE}/wiederherstellen"
ANNA = {
    "first_name": "Anna",
    "last_name": "Berger",
    "birth_date": "12.04.1968",
    "sex": "female",
    "insurance_type": "statutory",
    "insurance_number": "A123456789",
}
BERND = {
    "first_name": "Bernd",
    "last_name": "Huber",
    "birth_date": "03.09.1959",
    "sex": "male",
    "insurance_type": "statutory",
    "insurance_number": "B987654321",
}
FOREIGN_BACKUP = "praxisrecall-sicherung-2026-11-30-120000.db"
#: Page size of SQLite databases (default of SQLite).
PAGE_SIZE = 4096
PASSWORD = "PraxisRecall-Test"  # noqa: S105


@pytest.fixture
def folder(tmp_path):
    """Provide a backup folder; the dialog creates it."""
    return tmp_path / "sicherung"


@pytest.fixture
def admin(app):
    """Provide a logged-in session of the administration."""
    session = WebSession(app.test_client())
    session.login("thomas.brandt")
    return session


@pytest.fixture
def doctor(app):
    """Provide a logged-in session of the doctor."""
    session = WebSession(app.test_client())
    session.login("sabine.keller")
    return session


def create_patient(doctor, data) -> None:
    """Create a patient via the dialog D10."""
    assert doctor.post("/patienten/neu", data).status_code == 302


def last_names(services) -> set[str]:
    """Return the last names of all stored patients."""
    with services.database.unit_of_work() as uow:
        return set(uow.session.scalars(select(Patient.last_name)))


def backups_in(folder) -> list[str]:
    """Return the names of the backups in a folder."""
    return sorted(
        path.name for path in folder.glob("praxisrecall-sicherung-*.db")
    )


def create_backup(admin, folder) -> str:
    """Create a backup via the dialog and return its name."""
    before = set(backups_in(folder)) if folder.exists() else set()
    response = admin.post(PAGE, {"folder": str(folder), "aktion": "sichern"})
    assert response.status_code == 302
    # Show the confirmation, so that it does not appear on later pages.
    admin.client.get(response.headers["Location"])
    (name,) = set(backups_in(folder)) - before
    return name


def restore(admin, name):
    """Confirm the restore of a backup."""
    return admin.post(CONFIRM, {"datei": name, "bestaetigung": "ja"})


def actions(services) -> list[AccessAction]:
    """Return the recorded actions of the access protocol in order."""
    with services.database.unit_of_work() as uow:
        return list(
            uow.session.scalars(
                select(AccessLogEntry.action).order_by(AccessLogEntry.id)
            )
        )


def former_backup(path) -> None:
    """Create a backup as PraxisRecall stored it in schema version 8."""
    database = Database(path)
    database.create_schema()
    database.dispose()
    connection = sqlite3.connect(path)
    with connection:
        for column in ("title", "first_name", "last_name"):
            connection.execute(
                f"ALTER TABLE user_account DROP COLUMN {column}"
            )
        connection.execute(
            "INSERT INTO user_account (username, display_name, role, active,"
            " password_hash, must_change_password, is_test_account,"
            " failed_attempts, locked_until, created_at, version)"
            " VALUES ('tbrandt', 'Thomas Brandt', 'administration', 1, ?,"
            " 0, 1, 0, NULL, '2026-11-30 10:00:00.000000', 1)",
            (shared_hash(PASSWORD),),
        )
        connection.execute(
            "INSERT INTO system_info (id, schema_version, first_start_at,"
            " last_start_at, start_count) VALUES (1, 8,"
            " '2026-11-02 08:00:00.000000', '2026-11-30 08:00:00.000000', 9)"
        )
    connection.execute("PRAGMA journal_mode = DELETE")
    connection.close()


def change_backup(path, statement: str, *values) -> None:
    """Change a backup file directly, e.g. to damage it for a test."""
    connection = sqlite3.connect(path)
    with connection:
        connection.execute(statement, values)
    connection.close()


def test_only_the_administration_opens_the_dialog(app, admin):
    """Backups contain all patient data (NFA-02, table 7)."""
    assert admin.client.get(PAGE).status_code == 200
    for username in ("sabine.keller", "laura.weber"):
        other = WebSession(app.test_client())
        other.login(username)
        assert other.client.get(PAGE).status_code == 403
        assert other.post(PAGE, {"aktion": "sichern"}).status_code == 403
        assert other.post(CONFIRM, {"datei": "x"}).status_code == 403


def test_navigation_and_start_page_lead_to_the_dialog(admin):
    """D14 is reached like the other administration dialogs."""
    page = admin.client.get("/").get_data(as_text=True)
    assert page.count(f'href="{PAGE}"') == 2
    assert "Noch kein Sicherungsordner festgelegt." in (
        admin.client.get(PAGE).get_data(as_text=True)
    )


def test_backup_is_a_complete_self_contained_copy(admin, doctor, folder):
    """The backup holds all data in one file without -wal or -shm."""
    create_patient(doctor, ANNA)
    response = admin.post(PAGE, {"folder": str(folder), "aktion": "sichern"})
    (name,) = backups_in(folder)
    assert sorted(path.name for path in folder.iterdir()) == [name]
    with (folder / name).open("rb") as file:
        assert file.read(20)[18:20] == b"\x01\x01"
    connection = sqlite3.connect(folder / name)
    assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert connection.execute("SELECT last_name FROM patient").fetchall() == [
        ("Berger",)
    ]
    connection.close()
    page = admin.client.get(response.headers["Location"]).get_data(
        as_text=True
    )
    assert f"Sicherung {name} erstellt" in page
    assert f'value="{folder}"' in page
    assert name in page


def test_backup_is_recorded_in_the_access_protocol(admin, services, folder):
    """Copying all patient data is visible to the administration."""
    create_backup(admin, folder)
    assert actions(services).count(AccessAction.BACKUP_CREATED) == 1
    page = admin.client.get("/verwaltung/zugriffsprotokoll")
    assert "Datensicherung erstellt" in page.get_data(as_text=True)


def test_folder_must_be_a_full_reachable_path(admin, tmp_path):
    """Invalid folders are reported at the field (specification 6.3)."""
    blocker = tmp_path / "datei.txt"
    blocker.write_text("kein Ordner", encoding="utf-8")
    for entered, message in (
        ("", MSG_FOLDER_REQUIRED),
        ("Sicherung", MSG_FOLDER_ABSOLUTE),
        (str(blocker / "unter"), MSG_FOLDER_UNREACHABLE),
    ):
        response = admin.post(PAGE, {"folder": entered, "aktion": "sichern"})
        page = response.get_data(as_text=True)
        assert response.status_code == 200
        assert message in page
        assert 'aria-invalid="true"' in page
    assert not (tmp_path / "daten" / "backup_folder.txt").exists()


def test_folder_is_taken_over_without_quotation_marks(admin, folder):
    """A path copied with "Als Pfad kopieren" works unchanged."""
    response = admin.post(PAGE, {"folder": f'"{folder}"', "aktion": "ordner"})
    assert response.status_code == 302
    assert folder.is_dir()
    assert backups_in(folder) == []
    page = admin.client.get(PAGE).get_data(as_text=True)
    assert "Sicherungsordner übernommen." in page
    assert f'value="{folder}"' in page
    assert "liegen noch keine Sicherungen" in page


def test_hint_when_folder_and_data_share_a_drive(admin, folder, monkeypatch):
    """The backup is made anyway, but the risk is named (NFA-17)."""
    create_backup(admin, folder)
    hint = "Gleiches Laufwerk wie die Praxisdaten."
    assert hint in admin.client.get(PAGE).get_data(as_text=True)
    monkeypatch.setattr(backup_service, "same_drive", lambda *_: False)
    assert hint not in admin.client.get(PAGE).get_data(as_text=True)


def test_unreachable_folder_is_reported(admin, settings, tmp_path):
    """A disconnected drive is named instead of an empty list."""
    settings.backup_folder_path.write_text(
        str(tmp_path / "abgezogen"), encoding="utf-8"
    )
    page = admin.client.get(PAGE).get_data(as_text=True)
    assert "ist nicht erreichbar" in page


def test_failed_write_is_reported_without_partial_file(
    admin, folder, monkeypatch
):
    """A full or removed medium leaves no file that looks complete."""

    def removed_medium(_descriptor):
        raise OSError("Laufwerk entfernt")

    monkeypatch.setattr(backup_service.os, "fsync", removed_medium)
    response = admin.post(PAGE, {"folder": str(folder), "aktion": "sichern"})
    page = admin.client.get(response.headers["Location"])
    assert MSG_WRITE_FAILED in page.get_data(as_text=True)
    assert list(folder.iterdir()) == []


def test_restore_needs_a_chosen_folder(admin):
    """Without a backup folder there is nothing to restore."""
    page = admin.client.get(CONFIRM, query_string={"datei": FOREIGN_BACKUP})
    assert MSG_NO_FOLDER in page.get_data(as_text=True)


def test_list_shows_backups_newest_first(admin, folder, clock):
    """Other files in the folder are ignored."""
    first = create_backup(admin, folder)
    clock.advance(minutes=5)
    second = create_backup(admin, folder)
    (folder / "notizen.txt").write_text("privat", encoding="utf-8")
    (folder / f"{second}.part").write_bytes(b"")
    page = admin.client.get(PAGE).get_data(as_text=True)
    assert page.index(second) < page.index(first)
    assert "notizen.txt" not in page
    assert ".part" not in page


def test_backups_in_the_same_second_are_numbered(admin, folder):
    """Two backups never overwrite each other."""
    first = create_backup(admin, folder)
    second = create_backup(admin, folder)
    assert second == first.replace(".db", "-2.db")


def test_restore_returns_to_the_state_of_the_backup(
    admin, doctor, services, folder, clock
):
    """Test case of NFA-17: later changes disappear, earlier stay."""
    create_patient(doctor, ANNA)
    name = create_backup(admin, folder)
    clock.advance(minutes=1)
    create_patient(doctor, BERND)
    page = admin.client.get(CONFIRM, query_string={"datei": name})
    text = page.get_data(as_text=True)
    assert "1 Patient:in, 3 Benutzerkonten" in text
    assert "2 Patient:innen, 3 Benutzerkonten" in text
    assert "Alle Änderungen seit dieser Sicherung gehen verloren." in text
    response = restore(admin, name)
    assert response.status_code == 302
    assert response.headers["Location"] == "/anmelden"
    assert last_names(services) == {"Berger"}


def test_state_before_the_restore_is_saved_first(
    admin, doctor, services, folder, clock
):
    """A restore can itself be undone with the same dialog."""
    create_patient(doctor, ANNA)
    name = create_backup(admin, folder)
    clock.advance(minutes=1)
    create_patient(doctor, BERND)
    restore(admin, name)
    (safety,) = [
        backup
        for backup in backups_in(folder)
        if backup.endswith("-vor-wiederherstellung.db")
    ]
    connection = sqlite3.connect(folder / safety)
    rows = connection.execute("SELECT last_name FROM patient").fetchall()
    connection.close()
    assert sorted(rows) == [("Berger",), ("Huber",)]
    admin.login("thomas.brandt")
    restore(admin, safety)
    assert last_names(services) == {"Berger", "Huber"}


def test_restore_ends_all_sessions(app, admin, doctor, folder, settings):
    """Everybody logs in again and works with the restored data."""
    name = create_backup(admin, folder)
    key_before = settings.secret_key_path.read_text(encoding="ascii")
    response = restore(admin, name)
    login = admin.client.get(response.headers["Location"])
    assert "wurde aus der Sicherung vom" in login.get_data(as_text=True)
    assert admin.client.get("/").status_code == 302
    ended = doctor.client.get("/")
    assert ended.headers["Location"] == "/anmelden"
    page = doctor.client.get("/anmelden").get_data(as_text=True)
    assert MSG_SESSION_RESTORED in page
    assert settings.secret_key_path.read_text(encoding="ascii") != key_before
    doctor.login("sabine.keller")
    assert doctor.client.get("/").status_code == 200


def test_sessions_of_an_earlier_version_end_silently(app, doctor):
    """Sessions without key identifier stem from before this version."""
    with doctor.client.session_transaction() as session:
        del session["key_id"]
    assert doctor.client.get("/").headers["Location"] == "/anmelden"
    page = doctor.client.get("/anmelden").get_data(as_text=True)
    assert MSG_SESSION_RESTORED not in page


def test_restore_is_recorded_in_the_restored_protocol(admin, services, folder):
    """The restored protocol names who restored the data and when."""
    name = create_backup(admin, folder)
    restore(admin, name)
    recorded = actions(services)
    assert recorded[-1] is AccessAction.BACKUP_RESTORED
    # Created after the copy, the entry of the backup lives on only in
    # the backup made before the restore.
    assert AccessAction.BACKUP_CREATED not in recorded


def test_restore_requires_the_confirmation(admin, doctor, services, folder):
    """Without the check box nothing is replaced (D14)."""
    name = create_backup(admin, folder)
    create_patient(doctor, ANNA)
    response = admin.post(CONFIRM, {"datei": name})
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert MSG_CONFIRM in page
    assert 'aria-invalid="true"' in page
    assert last_names(services) == {"Berger"}
    assert backups_in(folder) == [name]


def test_invalid_file_is_not_restored(admin, doctor, services, folder):
    """A damaged or foreign file is rejected before anything happens."""
    create_backup(admin, folder)
    create_patient(doctor, ANNA)
    (folder / FOREIGN_BACKUP).write_bytes(b"keine Datenbank" * 100)
    page = admin.client.get(CONFIRM, query_string={"datei": FOREIGN_BACKUP})
    text = page.get_data(as_text=True)
    assert MSG_INVALID_BACKUP in text
    assert "Jetzt wiederherstellen" not in text
    response = restore(admin, FOREIGN_BACKUP)
    assert MSG_INVALID_BACKUP in response.get_data(as_text=True)
    assert last_names(services) == {"Berger"}
    assert not any("vor-wiederherstellung" in n for n in backups_in(folder))


def test_damaged_backup_is_rejected(admin, folder):
    """The integrity check finds damaged pages."""
    name = create_backup(admin, folder)
    data = bytearray((folder / name).read_bytes())
    data[PAGE_SIZE : 2 * PAGE_SIZE] = b"\xff" * PAGE_SIZE
    (folder / name).write_bytes(bytes(data))
    page = admin.client.get(CONFIRM, query_string={"datei": name})
    text = page.get_data(as_text=True)
    assert MSG_DAMAGED_BACKUP in text or MSG_INVALID_BACKUP in text
    assert "Jetzt wiederherstellen" not in text


def test_backup_of_a_newer_version_is_rejected(admin, folder):
    """An older program cannot read a newer schema."""
    name = create_backup(admin, folder)
    change_backup(
        folder / name,
        "UPDATE system_info SET schema_version = ?",
        SCHEMA_VERSION + 1,
    )
    page = admin.client.get(CONFIRM, query_string={"datei": name})
    assert "aus einer neueren Version" in page.get_data(as_text=True)


def test_backup_without_administration_is_rejected(admin, folder):
    """After a restore somebody must be able to manage PraxisRecall."""
    name = create_backup(admin, folder)
    change_backup(
        folder / name,
        "UPDATE user_account SET active = 0 WHERE role = 'administration'",
    )
    page = admin.client.get(CONFIRM, query_string={"datei": name})
    assert MSG_NO_ADMINISTRATION in page.get_data(as_text=True)


def test_backup_of_an_earlier_version_is_updated(app, admin, folder):
    """A backup of schema version 8 works after the restore (NFA-24)."""
    create_backup(admin, folder)
    former_backup(folder / FOREIGN_BACKUP)
    response = restore(admin, FOREIGN_BACKUP)
    assert response.status_code == 302
    database = app.extensions["praxisrecall"].database
    with database.unit_of_work() as uow:
        version = uow.session.scalar(select(SystemInfo.schema_version))
        account = uow.session.scalars(select(UserAccount)).one()
    assert version == SCHEMA_VERSION
    assert (account.username, account.first_name, account.last_name) == (
        "thomas.brandt",
        "Thomas",
        "Brandt",
    )
    admin.login("thomas.brandt", PASSWORD)
    assert admin.client.get(PAGE).status_code == 200


def test_unknown_names_are_not_found(admin, folder):
    """A name never leads outside the backup folder."""
    create_backup(admin, folder)
    for name in ("../daten/praxisrecall.db", FOREIGN_BACKUP, "secret.key"):
        page = admin.client.get(CONFIRM, query_string={"datei": name})
        assert page.status_code == 404
        assert restore(admin, name).status_code == 404


def test_restore_is_not_started_without_saving_the_state(
    admin, doctor, services, folder, monkeypatch
):
    """If the current state cannot be saved, nothing is replaced."""
    name = create_backup(admin, folder)
    create_patient(doctor, ANNA)
    store = BackupService._store

    def full_medium(service, staging, target, kind):
        if kind is BackupKind.BEFORE_RESTORE:
            raise DomainError(MSG_WRITE_FAILED)
        return store(service, staging, target, kind)

    monkeypatch.setattr(BackupService, "_store", full_medium)
    response = restore(admin, name)
    assert MSG_SAFETY_FAILED in response.get_data(as_text=True)
    assert last_names(services) == {"Berger"}
    assert admin.client.get(PAGE).status_code == 200


def test_busy_database_postpones_the_restore(
    admin, doctor, services, folder, monkeypatch
):
    """A request that does not end in time cancels the restore."""
    name = create_backup(admin, folder)
    create_patient(doctor, ANNA)

    def busy(*_, **__):
        raise TimeoutError

    monkeypatch.setattr(Database, "exclusive", busy)
    response = restore(admin, name)
    assert MSG_BUSY in response.get_data(as_text=True)
    assert last_names(services) == {"Berger"}


def test_failed_update_puts_the_previous_state_back(
    admin, doctor, services, folder, monkeypatch
):
    """The data are never left half restored."""
    name = create_backup(admin, folder)
    create_patient(doctor, ANNA)

    def broken_update(*_):
        raise RuntimeError("Update fehlgeschlagen")

    monkeypatch.setattr(Database, "upgrade_schema", broken_update)
    response = restore(admin, name)
    assert "Der bisherige Datenbestand ist unverändert." in (
        response.get_data(as_text=True)
    )
    assert last_names(services) == {"Berger"}
    assert doctor.client.get("/").status_code == 200


def test_units_of_work_wait_while_the_database_is_reserved(database):
    """Requests during a restore wait instead of reading half data."""
    database.create_schema()
    order = []

    def read():
        with database.unit_of_work() as uow:
            uow.session.execute(select(SystemInfo)).all()
        order.append("Lesen")

    with database.exclusive(timeout=5):
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        reader.join(0.3)
        assert reader.is_alive()
        order.append("Wiederherstellung")
    reader.join(5)
    assert order == ["Wiederherstellung", "Lesen"]


def test_restore_requires_the_reserved_database(database, tmp_path):
    """Replacing the file while requests run is not possible."""
    database.create_schema()
    with pytest.raises(RuntimeError):
        database.restore_from(tmp_path / "sicherung.db")
