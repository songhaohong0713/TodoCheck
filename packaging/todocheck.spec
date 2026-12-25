# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build for TodoCheck (Windows .exe folder, macOS .app).

Run from the repository root:

    pyinstaller packaging/todocheck.spec --noconfirm

Output: dist/TodoCheck/ (Windows/Linux) or dist/TodoCheck.app (macOS).
"""

import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
VERSION = re.search(
    r'__version__ = "([^"]+)"', (ROOT / "app" / "version.py").read_text(encoding="utf-8")
).group(1)
RESOURCES = ROOT / "app" / "resources"

if sys.platform == "win32":
    ICON = str(RESOURCES / "chick.ico")
elif sys.platform == "darwin":
    ICON = str(RESOURCES / "chick.png")  # converted to .icns (needs Pillow)
else:
    ICON = None

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=[
        (str(RESOURCES), "app/resources"),
        # License and third-party notices travel with every build.
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
        (str(ROOT / "licenses"), "licenses"),
    ],
    excludes=["tkinter", "unittest", "pytest", "PIL"],
    noarchive=False,
)

# Qt plugins drag in QML/Quick, PDF and virtual-keyboard libraries that a
# widgets app never loads; dropping them roughly halves the bundle.
UNUSED_QT = (
    "qt6qml", "qt6quick", "qt6pdf", "qt6virtualkeyboard",
    "qtqml", "qtquick", "qtpdf", "qtvirtualkeyboard",
    "libqpdf", "qpdf.dll", "libqtvirtualkeyboard", "qtvirtualkeyboardplugin",
)


def _keep(entry) -> bool:
    name = entry[0].replace("\\", "/").lower()
    return not any(token in name for token in UNUSED_QT)


a.binaries = [entry for entry in a.binaries if _keep(entry)]
a.datas = [entry for entry in a.datas if _keep(entry)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TodoCheck",
    console=False,
    icon=ICON,
    upx=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="TodoCheck", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="TodoCheck.app",
        icon=ICON,
        bundle_identifier="app.todocheck.TodoCheck",
        version=VERSION,
        info_plist={
            "CFBundleName": "TodoCheck",
            "CFBundleDisplayName": "TodoCheck",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            # Menu-bar app: no Dock icon, no app menu.
            "LSUIElement": True,
            "NSHighResolutionCapable": True,
            # PySide6 6.11 wheels are built for macOS 13+ (macosx_13_0 tag).
            "LSMinimumSystemVersion": "13.0",
        },
    )
