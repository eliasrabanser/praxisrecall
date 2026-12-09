"""
Fingerprints in the URLs of static files (Ä-30, AE-34).

The browser keeps static files for a long time (security.py). So that
an update still reaches every browser, url_for appends a short
fingerprint of the file content to each static URL, for example
/static/css/app.css?v=3f9a2c1b7d. A changed file gets a new URL, an
unchanged one keeps it. Fonts are loaded by the style sheet under their
plain names; a changed font would get a new file name.
"""

import hashlib
from pathlib import Path

from flask import Flask
from werkzeug.security import safe_join

#: Hexadecimal digits of the SHA-256 digest used as fingerprint.
FINGERPRINT_LENGTH = 10
#: Query parameter of the fingerprint.
FINGERPRINT_PARAMETER = "v"


def fingerprint(path: Path) -> str:
    """
    Compute the fingerprint of a file.

    input arguments:
    - path: path of the file
    dependencies:
    - hashlib.sha256
    output arguments:
    The first FINGERPRINT_LENGTH hexadecimal digits of the SHA-256
    digest of the content (str); raises OSError
    """
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:FINGERPRINT_LENGTH]


class Fingerprints:
    """Fingerprints of the static files, renewed when a file changes."""

    def __init__(self, folder: Path) -> None:
        """
        Prepare the fingerprints of a folder.

        input arguments:
        - folder: folder of the static files
        dependencies:
        - none
        output arguments:
        none
        """
        self._folder = folder
        self._known: dict[str, tuple[tuple[int, int], str]] = {}

    def of(self, filename: str) -> str | None:
        """
        Return the fingerprint of a static file.

        The digest is computed again only when time of change or size
        of the file differ, e.g. while the style sheet is being edited.

        input arguments:
        - filename: path of the file inside the folder
        dependencies:
        - safe_join, fingerprint
        output arguments:
        The fingerprint (str), or None for a missing file or a path
        outside the folder
        """
        joined = safe_join(str(self._folder), filename)
        if joined is None:
            return None
        path = Path(joined)
        try:
            status = path.stat()
            stamp = (status.st_mtime_ns, status.st_size)
            known = self._known.get(filename)
            if known is None or known[0] != stamp:
                known = (stamp, fingerprint(path))
                self._known[filename] = known
        except OSError:
            return None
        return known[1]


def register_assets(app: Flask) -> None:
    """
    Add the fingerprint to every URL of a static file.

    input arguments:
    - app: Flask application
    dependencies:
    - Fingerprints
    output arguments:
    none
    """
    fingerprints = Fingerprints(Path(app.static_folder))

    @app.url_defaults
    def add_fingerprint(endpoint: str, values: dict) -> None:
        """Append ?v=... to url_for("static", filename=...)."""
        if endpoint != "static" or FINGERPRINT_PARAMETER in values:
            return
        value = fingerprints.of(values.get("filename", ""))
        if value is not None:
            values[FINGERPRINT_PARAMETER] = value
