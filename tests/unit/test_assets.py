"""Tests of the fingerprints of static files (Ä-30, AE-34)."""

import os

from praxisrecall.web.assets import FINGERPRINT_LENGTH, Fingerprints


def test_fingerprint_follows_the_content(tmp_path):
    """Changed content gives a new fingerprint, equal content the same."""
    style = tmp_path / "css" / "app.css"
    style.parent.mkdir()
    style.write_text("body { color: black; }", encoding="utf-8")
    fingerprints = Fingerprints(tmp_path)
    first = fingerprints.of("css/app.css")
    assert len(first) == FINGERPRINT_LENGTH
    assert fingerprints.of("css/app.css") == first
    style.write_text("body { color: navy; }", encoding="utf-8")
    later = os.stat(style).st_mtime_ns + 1_000_000_000
    os.utime(style, ns=(later, later))
    assert fingerprints.of("css/app.css") != first


def test_missing_or_outside_files_get_no_fingerprint(tmp_path):
    """Unknown names keep their plain URL; nothing outside is read."""
    (tmp_path.parent / "geheim.txt").write_text("x", encoding="utf-8")
    fingerprints = Fingerprints(tmp_path)
    assert fingerprints.of("fehlt.css") is None
    assert fingerprints.of("../geheim.txt") is None
