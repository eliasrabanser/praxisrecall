"""Tests of logging configuration and German display filters."""

import logging
import re
from datetime import datetime

from praxisrecall.logging_config import LOG_FILENAME, configure_logging
from praxisrecall.web.filters import format_local_datetime


def test_logging_writes_to_file_in_data_directory(tmp_path):
    """Technical events are written to the log file (R03 diagnosis)."""
    root = logging.getLogger()
    handlers_before = list(root.handlers)
    try:
        log_file = configure_logging(tmp_path)
        logging.getLogger("praxisrecall.test").info("Testeintrag")
        for handler in root.handlers:
            handler.flush()
        assert log_file == tmp_path / LOG_FILENAME
        assert "Testeintrag" in log_file.read_text(encoding="utf-8")
    finally:
        for handler in root.handlers[:]:
            if handler not in handlers_before:
                root.removeHandler(handler)
                handler.close()


def test_local_datetime_uses_german_format():
    """Points in time appear as DD.MM.YYYY, HH:MM Uhr."""
    text = format_local_datetime(datetime(2026, 11, 29, 9, 5))
    assert re.fullmatch(r"\d{2}\.\d{2}\.2026, \d{2}:\d{2} Uhr", text)


def test_missing_datetime_is_shown_as_dash():
    """A missing point in time is shown as a dash."""
    assert format_local_datetime(None) == "-"
