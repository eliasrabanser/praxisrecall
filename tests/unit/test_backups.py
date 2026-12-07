"""Tests of backup names, the maintenance gate and helpers (NFA-17)."""

import threading
import time
from datetime import datetime

import pytest

from praxisrecall.domain.backups import (
    BackupKind,
    backup_name,
    parse_backup_name,
)
from praxisrecall.domain.errors import ValidationError
from praxisrecall.persistence.gate import MaintenanceGate
from praxisrecall.services.backup_service import (
    MSG_FOLDER_ABSOLUTE,
    MSG_FOLDER_REQUIRED,
    folder_from_text,
    same_drive,
)
from praxisrecall.web.filters import format_datetime, format_size

CREATED = datetime(2026, 12, 7, 14, 30, 12)
#: Waiting time in which a blocked thread must not get ahead.
PAUSE = 0.2
#: Upper limit for every wait, so that a fault cannot hang the tests.
LIMIT = 5


def run(target) -> threading.Thread:
    """Start a function in a thread of its own."""
    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    return thread


def test_backup_names_state_the_creation_time():
    """The file explorer shows when a backup was made (D14)."""
    assert (
        backup_name(CREATED, BackupKind.MANUAL)
        == "praxisrecall-sicherung-2026-12-07-143012.db"
    )
    assert (
        backup_name(CREATED, BackupKind.BEFORE_RESTORE)
        == "praxisrecall-sicherung-2026-12-07-143012-vor-wiederherstellung.db"
    )


def test_backups_in_the_same_second_get_numbers():
    """A second backup never overwrites the first one."""
    first = backup_name(CREATED, BackupKind.MANUAL)
    second = backup_name(CREATED, BackupKind.MANUAL, {first})
    third = backup_name(CREATED, BackupKind.MANUAL, {first, second})
    assert second == "praxisrecall-sicherung-2026-12-07-143012-2.db"
    assert third == "praxisrecall-sicherung-2026-12-07-143012-3.db"


def test_names_are_read_back():
    """Time, number and occasion are read from the file name."""
    for kind in BackupKind:
        name = backup_name(CREATED, kind, {backup_name(CREATED, kind)})
        parsed = parse_backup_name(name)
        assert (parsed.created_at, parsed.number, parsed.kind) == (
            CREATED,
            2,
            kind,
        )


@pytest.mark.parametrize(
    "name",
    [
        "praxisrecall.db",
        "secret.key",
        "../praxisrecall-sicherung-2026-12-07-143012.db",
        "praxisrecall-sicherung-2026-12-07-143012.db.part",
        "praxisrecall-sicherung-2026-13-07-143012.db",
        "praxisrecall-sicherung-2026-12-07-143012-1.db",
        "praxisrecall-sicherung-2026-12-07-1430.db",
        "praxisrecall-sicherung-2026-12-07-143012-kopie.db",
    ],
)
def test_other_files_are_no_backups(name):
    """Only names of backups are listed and restored."""
    assert parse_backup_name(name) is None


def test_occasions_have_german_labels():
    """The list of D14 names the occasion of every backup."""
    assert BackupKind.MANUAL.label == "Manuell"
    assert BackupKind.BEFORE_RESTORE.label == "Vor Wiederherstellung"


def test_folder_needs_a_full_path(tmp_path):
    """A relative path would depend on the program folder."""
    with pytest.raises(ValidationError) as empty:
        folder_from_text("   ")
    assert empty.value.field_errors == {"folder": MSG_FOLDER_REQUIRED}
    with pytest.raises(ValidationError) as relative:
        folder_from_text("Sicherung")
    assert relative.value.field_errors == {"folder": MSG_FOLDER_ABSOLUTE}
    assert folder_from_text(f' "{tmp_path}" ') == tmp_path


def test_same_drive_compares_the_devices(tmp_path):
    """Folders on one file system share the device."""
    assert same_drive(tmp_path, tmp_path.parent)
    assert not same_drive(tmp_path / "fehlt", tmp_path)


def test_sizes_and_times_are_shown_in_german():
    """Sizes with decimal comma, times as in the access protocol."""
    assert format_size(512) == "512 Byte"
    assert format_size(870_400) == "850 KB"
    assert format_size(4_404_019) == "4,2 MB"
    assert format_datetime(CREATED) == "07.12.2026, 14:30:12 Uhr"


def test_units_of_work_pass_the_gate_side_by_side():
    """Normal operation is not serialized by the gate."""
    gate = MaintenanceGate()
    together = threading.Barrier(2, timeout=LIMIT)
    errors = []

    def work():
        with gate.passage():
            try:
                together.wait()
            except threading.BrokenBarrierError as error:
                errors.append(error)

    threads = [run(work), run(work)]
    for thread in threads:
        thread.join(LIMIT)
    assert errors == []


def test_maintenance_waits_for_running_units_of_work():
    """A restore starts only when no unit of work is running."""
    gate = MaintenanceGate()
    inside, release = threading.Event(), threading.Event()
    order = []

    def work():
        with gate.passage():
            inside.set()
            release.wait(LIMIT)
            order.append("Arbeit beendet")

    def maintain():
        with gate.closed(LIMIT):
            order.append("Wartung")

    worker = run(work)
    inside.wait(LIMIT)
    maintenance = run(maintain)
    time.sleep(PAUSE)
    assert order == []
    release.set()
    worker.join(LIMIT)
    maintenance.join(LIMIT)
    assert order == ["Arbeit beendet", "Wartung"]


def test_units_of_work_wait_during_maintenance():
    """No request reads the database while it is being replaced."""
    gate = MaintenanceGate()
    started, finish = threading.Event(), threading.Event()
    order = []

    def maintain():
        with gate.closed(LIMIT):
            started.set()
            finish.wait(LIMIT)
            order.append("Wartung")

    def work():
        with gate.passage():
            order.append("Arbeit")

    maintenance = run(maintain)
    started.wait(LIMIT)
    worker = run(work)
    time.sleep(PAUSE)
    assert order == []
    finish.set()
    maintenance.join(LIMIT)
    worker.join(LIMIT)
    assert order == ["Wartung", "Arbeit"]


def test_nested_units_of_work_never_wait():
    """A thread inside the gate enters again despite waiting maintenance."""
    gate = MaintenanceGate()
    inside = threading.Event()
    order = []

    def work():
        with gate.passage():
            inside.set()
            time.sleep(PAUSE)
            with gate.passage():
                order.append("verschachtelt")

    def maintain():
        with gate.closed(LIMIT):
            order.append("Wartung")

    worker = run(work)
    inside.wait(LIMIT)
    maintenance = run(maintain)
    worker.join(LIMIT)
    maintenance.join(LIMIT)
    assert order == ["verschachtelt", "Wartung"]


def test_the_maintenance_thread_passes_its_own_gate():
    """The restore itself reads and writes while the gate is closed."""
    gate = MaintenanceGate()
    with gate.closed(LIMIT):
        assert gate.held()
        with gate.passage(), gate.passage():
            pass
    assert not gate.held()


def test_maintenance_gives_up_and_reopens_the_gate():
    """A unit of work that does not end delays no request forever."""
    gate = MaintenanceGate()
    inside, release = threading.Event(), threading.Event()

    def work():
        with gate.passage():
            inside.set()
            release.wait(LIMIT)

    worker = run(work)
    inside.wait(LIMIT)
    with pytest.raises(TimeoutError), gate.closed(PAUSE):
        pass
    with gate.passage():
        assert not gate.held()
    release.set()
    worker.join(LIMIT)


def test_maintenance_cannot_start_inside_a_unit_of_work():
    """Waiting for oneself would never end."""
    gate = MaintenanceGate()
    with gate.passage(), pytest.raises(RuntimeError), gate.closed(LIMIT):
        pass
