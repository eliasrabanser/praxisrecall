"""
Build the program package of PraxisRecall for delivery (AE-06).

Runs PyInstaller with praxisrecall.spec and packs the program folder
into a ZIP archive. PyInstaller builds for the platform it runs on, so
the Windows program package must be built on Windows (see README).
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PROGRAM_FOLDER = DIST / "PraxisRecall"


def main() -> int:
    """
    Build the program folder and the ZIP archive.

    input arguments:
    - none
    dependencies:
    - PyInstaller (development dependency)
    output arguments:
    Exit code (0 = success)
    """
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(ROOT / "praxisrecall.spec"),
    ]
    # The command consists of fixed arguments only.
    subprocess.run(command, check=True, cwd=ROOT)  # noqa: S603
    platform = "windows" if sys.platform == "win32" else sys.platform
    archive = shutil.make_archive(
        str(DIST / f"PraxisRecall-{platform}"),
        "zip",
        root_dir=DIST,
        base_dir=PROGRAM_FOLDER.name,
    )
    print(f"Programmordner: {PROGRAM_FOLDER}")
    print(f"ZIP-Archiv:     {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
