"""
Configuration of PraxisRecall.

The settings determine where the application stores its data and on
which address the server listens. All data live in a fixed data
directory outside the program folder, so that they survive restarts,
crashes and updates of the application (NFA-24, AE-03).
"""

import os
import secrets
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from praxisrecall import APP_NAME

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
DATABASE_FILENAME = "praxisrecall.db"
# File name only; the key itself is generated at runtime.
SECRET_KEY_FILENAME = "secret.key"  # noqa: S105
LOG_DIRNAME = "logs"
#: Remembers the backup folder chosen in D14 (NFA-17); a restore does
#: not change it, because it lies outside the database.
BACKUP_FOLDER_FILENAME = "backup_folder.txt"

# Environment variables for development, tests and special setups.
ENV_DATA_DIR = "PRAXISRECALL_DATA_DIR"
ENV_PORT = "PRAXISRECALL_PORT"
ENV_NO_BROWSER = "PRAXISRECALL_NO_BROWSER"
ENV_NO_TEST_DATA = "PRAXISRECALL_NO_TEST_DATA"
ENV_TEST_PATIENTS = "PRAXISRECALL_TEST_PATIENTS"
#: Persons of the test data created on the first start (US-21 AK 1).
DEFAULT_TEST_PATIENTS = 60
MIN_TEST_PATIENTS, MAX_TEST_PATIENTS = 50, 10_000

_TRUE_VALUES = frozenset({"1", "true", "yes", "ja"})
_MIN_PORT = 1024
_MAX_PORT = 65535


def default_data_dir(
    platform: str = sys.platform,
    environ: Mapping[str, str] = os.environ,
) -> Path:
    """
    Determine the default data directory of the current user.

    On Windows the directory lies below %LOCALAPPDATA%, on other systems
    below $XDG_DATA_HOME (default ~/.local/share). Both lie outside the
    program folder (NFA-24).

    input arguments:
    - platform: platform identifier as given by sys.platform
    - environ: environment variables to evaluate
    dependencies:
    - none
    output arguments:
    Path of the data directory (it may not exist yet)
    """
    if platform == "win32":
        base = environ.get("LOCALAPPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
        return root / APP_NAME
    base = environ.get("XDG_DATA_HOME")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / APP_NAME.lower()


def is_frozen() -> bool:
    """
    Check whether the application runs as program package.

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    True if started from the PyInstaller package, otherwise False
    """
    return bool(getattr(sys, "frozen", False))


def program_dir() -> Path:
    """
    Determine the folder that contains the running program.

    For the delivered program package this is the folder of the
    executable, otherwise the folder of the Python package.

    input arguments:
    - none
    dependencies:
    - is_frozen
    output arguments:
    Path of the program folder
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def load_or_create_secret_key(path: Path) -> str:
    """
    Load the secret key for signed session cookies or create it.

    The key is generated once with a cryptographically secure random
    generator and stored in the data directory, so that sessions stay
    valid after a restart and no key is part of the source code.

    input arguments:
    - path: path of the key file
    dependencies:
    - none
    output arguments:
    The secret key as hexadecimal string
    """
    if path.exists():
        key = path.read_text(encoding="ascii").strip()
        if len(key) >= 64:
            return key
    return renew_secret_key(path)


def renew_secret_key(path: Path) -> str:
    """
    Create a new secret key and store it in place of the old one.

    Session cookies signed with the old key become invalid, so a new
    key ends all sessions, also after a restart (NFA-17, AE-33).

    input arguments:
    - path: path of the key file
    dependencies:
    - none
    output arguments:
    The new secret key as hexadecimal string
    """
    key = secrets.token_hex(32)
    # Restrict the file to its owner where the platform supports it.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="ascii") as file:
        file.write(key)
    return key


def _parse_port(value: str | None) -> int:
    """
    Convert a configured port into a valid TCP port number.

    input arguments:
    - value: configured port as text, or None
    dependencies:
    - none
    output arguments:
    The configured port, or DEFAULT_PORT if it is missing or invalid
    """
    if not value:
        return DEFAULT_PORT
    try:
        port = int(value)
    except ValueError:
        return DEFAULT_PORT
    return port if _MIN_PORT <= port <= _MAX_PORT else DEFAULT_PORT


def _parse_patients(value: str | None) -> int:
    """
    Convert the configured number of test persons into a valid number.

    input arguments:
    - value: configured number as text, or None
    dependencies:
    - none
    output arguments:
    The configured number, or DEFAULT_TEST_PATIENTS if it is missing or
    outside 50 to 10,000
    """
    text = (value or "").strip()
    if not text.isdigit():
        return DEFAULT_TEST_PATIENTS
    number = int(text)
    if MIN_TEST_PATIENTS <= number <= MAX_TEST_PATIENTS:
        return number
    return DEFAULT_TEST_PATIENTS


@dataclass(frozen=True)
class Settings:
    """
    Runtime settings of PraxisRecall.

    attributes:
    - data_dir: directory for database, secret key and log files
    - host: address the server listens on; 127.0.0.1 keeps the server
      unreachable from other computers (NFA-07)
    - port: preferred TCP port of the server
    - open_browser: True if the launcher opens the start page
    - test_data: True to create synthetic test data on the first start
      (US-21); off unless read from the environment, so that automated
      tests start with an empty database
    - test_patients: number of persons of the test data
    """

    data_dir: Path
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    open_browser: bool = True
    test_data: bool = False
    test_patients: int = DEFAULT_TEST_PATIENTS

    @property
    def database_path(self) -> Path:
        """Return the path of the SQLite database file."""
        return self.data_dir / DATABASE_FILENAME

    @property
    def secret_key_path(self) -> Path:
        """Return the path of the file with the secret session key."""
        return self.data_dir / SECRET_KEY_FILENAME

    @property
    def log_dir(self) -> Path:
        """Return the directory of the technical log files."""
        return self.data_dir / LOG_DIRNAME

    @property
    def backup_folder_path(self) -> Path:
        """Return the path of the file naming the backup folder."""
        return self.data_dir / BACKUP_FOLDER_FILENAME

    @classmethod
    def from_environment(
        cls, environ: Mapping[str, str] = os.environ
    ) -> "Settings":
        """
        Create the settings from defaults and environment variables.

        input arguments:
        - environ: environment variables to evaluate
        dependencies:
        - default_data_dir, _parse_port, _parse_patients
        output arguments:
        The settings of the running application (Settings)
        """
        configured = environ.get(ENV_DATA_DIR, "").strip()
        data_dir = (
            Path(configured)
            if configured
            else default_data_dir(environ=environ)
        )
        no_browser = environ.get(ENV_NO_BROWSER, "").strip().lower()
        no_test_data = environ.get(ENV_NO_TEST_DATA, "").strip().lower()
        return cls(
            data_dir=data_dir.expanduser().absolute(),
            port=_parse_port(environ.get(ENV_PORT)),
            open_browser=no_browser not in _TRUE_VALUES,
            test_data=no_test_data not in _TRUE_VALUES,
            test_patients=_parse_patients(environ.get(ENV_TEST_PATIENTS)),
        )

    def ensure_directories(self) -> None:
        """
        Create the data and log directories if they do not exist.

        input arguments:
        - none
        dependencies:
        - none
        output arguments:
        none
        """
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(exist_ok=True)
