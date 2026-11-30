# PyInstaller build specification of PraxisRecall (AE-06).
#
# Builds a program folder ("onedir") with PraxisRecall.exe, which opens a
# console window with address and data location. Templates, styles and
# fonts are copied into the package. Build with:
#     python scripts/build_exe.py

from pathlib import Path

ROOT = Path(SPECPATH)
SRC = ROOT / "src"
WEB = SRC / "praxisrecall" / "web"
ICON = ROOT / "packaging" / "praxisrecall.ico"

a = Analysis(
    [str(SRC / "praxisrecall" / "__main__.py")],
    pathex=[str(SRC)],
    datas=[
        (str(WEB / "templates"), "praxisrecall/web/templates"),
        (str(WEB / "static"), "praxisrecall/web/static"),
    ],
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PraxisRecall",
    console=True,
    upx=False,
    icon=str(ICON) if ICON.exists() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="PraxisRecall", upx=False)
