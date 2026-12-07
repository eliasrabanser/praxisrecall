"""Tests of the configuration and the data directory (NFA-24)."""

from pathlib import Path

from praxisrecall.config import (
    DEFAULT_PORT,
    DEFAULT_TEST_PATIENTS,
    ENV_DATA_DIR,
    ENV_NO_BROWSER,
    ENV_NO_TEST_DATA,
    ENV_PORT,
    ENV_TEST_PATIENTS,
    Settings,
    default_data_dir,
    load_or_create_secret_key,
    program_dir,
    renew_secret_key,
)


def test_windows_data_dir_lies_in_localappdata():
    """On Windows the data lie in the folder PraxisRecall of LOCALAPPDATA."""
    local = r"C:\Users\Keller\AppData\Local"
    result = default_data_dir("win32", {"LOCALAPPDATA": local})
    assert result == Path(local) / "PraxisRecall"


def test_windows_data_dir_falls_back_to_user_profile():
    """Without %LOCALAPPDATA% the directory in the profile is used."""
    result = default_data_dir("win32", {})
    expected = Path.home() / "AppData" / "Local" / "PraxisRecall"
    assert result == expected


def test_other_platforms_use_xdg_data_home():
    """On Linux and macOS the data lie below $XDG_DATA_HOME."""
    result = default_data_dir("linux", {"XDG_DATA_HOME": "/srv/daten"})
    assert result == Path("/srv/daten") / "praxisrecall"


def test_default_data_dir_lies_outside_program_folder():
    """The database is never stored in the program folder (NFA-24)."""
    assert not default_data_dir().is_relative_to(program_dir())


def test_environment_overrides_data_dir_port_and_browser(tmp_path):
    """Environment variables configure data directory, port, browser."""
    environ = {
        ENV_DATA_DIR: str(tmp_path),
        ENV_PORT: "5123",
        ENV_NO_BROWSER: "1",
    }
    settings = Settings.from_environment(environ)
    assert settings.data_dir == tmp_path
    assert settings.port == 5123
    assert settings.open_browser is False
    assert settings.database_path == tmp_path / "praxisrecall.db"


def test_invalid_ports_fall_back_to_default(tmp_path):
    """Unusable port values lead to the default port."""
    for value in ("abc", "80", "70000", ""):
        environ = {ENV_DATA_DIR: str(tmp_path), ENV_PORT: value}
        assert Settings.from_environment(environ).port == DEFAULT_PORT


def test_secret_key_is_created_once_and_reused(tmp_path):
    """The session key is generated once and stays after a restart."""
    path = tmp_path / "secret.key"
    first = load_or_create_secret_key(path)
    second = load_or_create_secret_key(path)
    assert first == second
    assert len(first) == 64


def test_secret_keys_differ_between_installations(tmp_path):
    """Each installation gets its own random session key."""
    first = load_or_create_secret_key(tmp_path / "a.key")
    second = load_or_create_secret_key(tmp_path / "b.key")
    assert first != second


def test_renewed_secret_key_replaces_the_stored_one(tmp_path):
    """A restore ends all sessions, also after a restart (NFA-17)."""
    path = tmp_path / "secret.key"
    first = load_or_create_secret_key(path)
    renewed = renew_secret_key(path)
    assert renewed != first
    assert len(renewed) == 64
    assert load_or_create_secret_key(path) == renewed


def test_backup_folder_is_remembered_in_the_data_directory(tmp_path):
    """The chosen backup folder lies outside the database (NFA-17)."""
    settings = Settings(data_dir=tmp_path)
    assert settings.backup_folder_path.parent == tmp_path


def test_test_data_are_created_unless_switched_off(tmp_path):
    """Test data on the first start, off by environment variable (US-21)."""
    environ = {ENV_DATA_DIR: str(tmp_path)}
    settings = Settings.from_environment(environ)
    assert settings.test_data is True
    assert settings.test_patients == DEFAULT_TEST_PATIENTS
    environ[ENV_NO_TEST_DATA] = "ja"
    assert Settings.from_environment(environ).test_data is False
    assert Settings(data_dir=tmp_path).test_data is False


def test_number_of_test_persons_is_limited(tmp_path):
    """50 to 10,000 persons; other values give the default (NFA-15)."""
    for value, expected in (
        ("1000", 1000),
        ("50", 50),
        ("49", DEFAULT_TEST_PATIENTS),
        ("10001", DEFAULT_TEST_PATIENTS),
        ("viele", DEFAULT_TEST_PATIENTS),
    ):
        environ = {ENV_DATA_DIR: str(tmp_path), ENV_TEST_PATIENTS: value}
        assert Settings.from_environment(environ).test_patients == expected
