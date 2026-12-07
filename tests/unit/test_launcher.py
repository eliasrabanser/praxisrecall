"""Tests of the start logic: port selection and single instance."""

import socket
import threading

import pytest
from werkzeug.serving import make_server

from praxisrecall import launcher
from praxisrecall.config import Settings
from praxisrecall.launcher import choose_port, port_is_free, probe_instance

HOST = "127.0.0.1"


def test_preferred_port_is_used_when_free():
    """A free preferred port is used directly."""
    port, running = choose_port(
        HOST, 5000, is_free=lambda h, p: True, probe=lambda h, p: False
    )
    assert (port, running) == (5000, False)


def test_running_instance_is_detected():
    """A busy port with PraxisRecall means: already running (AE-07)."""
    port, running = choose_port(
        HOST, 5000, is_free=lambda h, p: False, probe=lambda h, p: True
    )
    assert (port, running) == (5000, True)


def test_port_used_by_other_program_is_skipped():
    """A port used by another program is skipped."""
    port, running = choose_port(
        HOST,
        5000,
        is_free=lambda h, p: p == 5002,
        probe=lambda h, p: False,
    )
    assert (port, running) == (5002, False)


def test_start_fails_when_all_ports_are_busy():
    """Without a free port the start is aborted with a message."""
    with pytest.raises(RuntimeError, match="Kein freier Port"):
        choose_port(
            HOST,
            5000,
            is_free=lambda h, p: False,
            probe=lambda h, p: False,
            attempts=3,
        )


def test_port_is_free_detects_bound_port():
    """A port bound by another socket is reported as busy."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as blocker:
        blocker.bind((HOST, 0))
        blocker.listen()
        busy_port = blocker.getsockname()[1]
        assert port_is_free(HOST, busy_port) is False


def test_probe_recognizes_running_praxisrecall(app):
    """The health check recognizes a running PraxisRecall server."""
    server = make_server(HOST, 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert probe_instance(HOST, server.server_port) is True
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_probe_returns_false_without_server():
    """Without a server on the port the health check fails."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as free:
        free.bind((HOST, 0))
        free_port = free.getsockname()[1]
    assert probe_instance(HOST, free_port) is False


def test_server_listens_only_on_the_local_computer(monkeypatch, tmp_path):
    """The server binds to 127.0.0.1 and offers no other address (NFA-07)."""
    options = {}
    monkeypatch.setattr(
        launcher, "choose_port", lambda host, port: (port, False)
    )
    monkeypatch.setattr(launcher, "create_app", lambda settings: object())
    monkeypatch.setattr(
        launcher, "serve", lambda app, **values: options.update(values)
    )
    settings = Settings.from_environment(
        {
            "PRAXISRECALL_DATA_DIR": str(tmp_path),
            "PRAXISRECALL_NO_BROWSER": "1",
            # A request for all interfaces must have no effect.
            "PRAXISRECALL_HOST": "0.0.0.0",  # noqa: S104
        }
    )
    assert launcher._run(settings) == 0
    assert options["host"] == HOST
