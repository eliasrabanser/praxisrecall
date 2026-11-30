"""
Start of the PraxisRecall server (NFA-19, AE-06, AE-07).

A double click on the program starts the server on 127.0.0.1, opens the
start page in the default browser and shows address and data directory
in the console window. Closing the console window stops the server. If
PraxisRecall is already running, only the browser is opened, so that no
second server works on the same database.
"""

import json
import logging
import os
import socket
import threading
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable

from waitress import serve

from praxisrecall import APP_NAME, __version__
from praxisrecall.config import Settings, is_frozen
from praxisrecall.logging_config import configure_logging
from praxisrecall.web import create_app

logger = logging.getLogger(__name__)

#: Number of consecutive ports tried if the preferred port is in use.
PORT_ATTEMPTS = 10
#: Worker threads of the server; enough for several workstations.
SERVER_THREADS = 8
_PROBE_TIMEOUT_SECONDS = 1.0
_BROWSER_DELAY_SECONDS = 1.0


def port_is_free(host: str, port: int) -> bool:
    """
    Check whether a TCP port can be bound on the given address.

    input arguments:
    - host: network address, e.g. 127.0.0.1
    - port: TCP port to check
    dependencies:
    - none
    output arguments:
    True if the port is free, otherwise False
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "posix":
            # Like the server, ignore connections that are still closing
            # (TIME_WAIT), so that a quick restart keeps the port. On
            # Windows this option would allow sharing a port in use.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def probe_instance(host: str, port: int) -> bool:
    """
    Check whether PraxisRecall answers on the given port.

    input arguments:
    - host: network address of the server
    - port: TCP port of the server
    dependencies:
    - health endpoint of the web layer (/health)
    output arguments:
    True if a PraxisRecall server answers, otherwise False
    """
    url = f"http://{host}:{port}/health"
    try:
        # The URL is built from the configured local address only.
        with urllib.request.urlopen(  # noqa: S310
            url, timeout=_PROBE_TIMEOUT_SECONDS
        ) as response:
            payload = json.load(response)
    except (OSError, ValueError, urllib.error.URLError):
        return False
    return isinstance(payload, dict) and payload.get("app") == APP_NAME


def choose_port(
    host: str,
    preferred: int,
    is_free: Callable[[str, int], bool] = port_is_free,
    probe: Callable[[str, int], bool] = probe_instance,
    attempts: int = PORT_ATTEMPTS,
) -> tuple[int, bool]:
    """
    Choose the port of the server and detect a running instance.

    Starting with the preferred port, the first free port is chosen. A
    busy port on which PraxisRecall answers means that the application
    is already running (AE-07).

    input arguments:
    - host: network address of the server
    - preferred: preferred TCP port
    - is_free: function that checks whether a port is free
    - probe: function that checks whether PraxisRecall answers on a port
    - attempts: number of consecutive ports to try
    dependencies:
    - port_is_free, probe_instance (defaults)
    output arguments:
    Tuple of the port and a flag that is True if PraxisRecall is
    already running on that port
    """
    for port in range(preferred, preferred + attempts):
        if is_free(host, port):
            return port, False
        if probe(host, port):
            return port, True
    last = preferred + attempts - 1
    raise RuntimeError(
        f"Kein freier Port zwischen {preferred} und {last} gefunden."
    )


def _print_banner(url: str, settings: Settings) -> None:
    """
    Show address, data location and stop hint in the console.

    input arguments:
    - url: address of the start page
    - settings: settings of the running application
    dependencies:
    - none
    output arguments:
    none
    """
    lines = (
        f"{APP_NAME} {__version__} - Prototyp mit synthetischen Testdaten",
        "",
        f"Adresse:     {url}",
        "             (nur auf diesem Rechner erreichbar)",
        f"Datenbank:   {settings.database_path}",
        f"Protokolle:  {settings.log_dir}",
        "",
        "Zum Beenden dieses Fenster schließen oder Strg+C drücken.",
    )
    print("\n".join(lines), flush=True)


def _pause_before_exit() -> None:
    """
    Keep the console window of the program package open after an error.

    Without the pause, the window of a double-clicked program would
    close before the error message can be read.

    input arguments:
    - none
    dependencies:
    - is_frozen
    output arguments:
    none
    """
    if not is_frozen():
        return
    try:
        input("Zum Schließen die Eingabetaste drücken ...")
    except EOFError:
        pass


def _run(settings: Settings) -> int:
    """
    Start the server or open the browser of a running instance.

    input arguments:
    - settings: settings of the application
    dependencies:
    - choose_port, create_app, waitress.serve
    output arguments:
    Exit code of the program (0 = success)
    """
    port, already_running = choose_port(settings.host, settings.port)
    url = f"http://{settings.host}:{port}/"
    if already_running:
        print(f"{APP_NAME} läuft bereits: {url}", flush=True)
        if settings.open_browser:
            webbrowser.open(url)
        return 0
    app = create_app(settings)
    _print_banner(url, settings)
    logger.info("Start von %s %s auf %s", APP_NAME, __version__, url)
    if settings.open_browser:
        threading.Timer(
            _BROWSER_DELAY_SECONDS, webbrowser.open, args=(url,)
        ).start()
    serve(app, host=settings.host, port=port, threads=SERVER_THREADS)
    return 0


def main() -> int:
    """
    Start PraxisRecall (entry point of the program).

    input arguments:
    - none
    dependencies:
    - Settings.from_environment, configure_logging, _run
    output arguments:
    Exit code of the program (0 = success, 1 = error)
    """
    settings = Settings.from_environment()
    settings.ensure_directories()
    log_file = configure_logging(settings.log_dir)
    try:
        return _run(settings)
    except KeyboardInterrupt:
        return 0
    except Exception:
        logger.exception("Start fehlgeschlagen")
        print(
            f"{APP_NAME} konnte nicht gestartet werden. "
            f"Details stehen in {log_file}",
            flush=True,
        )
        _pause_before_exit()
        return 1
