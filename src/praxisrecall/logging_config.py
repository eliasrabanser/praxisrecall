"""
Logging configuration of PraxisRecall.

Technical events are written to a rotating log file in the data
directory; warnings and errors also appear in the console window. Log
entries must never contain medical content. The access protocol
required by NFA-03 is kept separately in the database.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILENAME = "praxisrecall.log"
_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 5
_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging(log_dir: Path, level: int = logging.INFO) -> Path:
    """
    Configure the root logger for file and console output.

    input arguments:
    - log_dir: existing directory for the log files
    - level: minimum level of the entries in the log file
    dependencies:
    - none
    output arguments:
    Path of the log file
    """
    log_file = log_dir / LOG_FILENAME
    formatter = logging.Formatter(_FORMAT)
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(file_handler)
    root.addHandler(console_handler)
    return log_file
