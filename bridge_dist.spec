# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for German Anki Helper Bridge — Windows standalone executable.

Build command:
    pyinstaller bridge_dist.spec --noconfirm

Output:
    dist/GermanAnkiHelperBridge/GermanAnkiHelperBridge.exe   (one-folder build)

For a single-file exe instead, change onefile=True below (slower startup but
easier distribution).
"""

import sys
from pathlib import Path

ROOT = Path(SPECPATH)

# ---------------------------------------------------------------------------
# Collect all hidden imports that PyInstaller tends to miss
# ---------------------------------------------------------------------------
hidden_imports = [
    # pydantic / pydantic-settings
    "pydantic",
    "pydantic_settings",
    "pydantic.v1",
    # httpx and its transport
    "httpx",
    "httpcore",
    "h11",
    "certifi",
    # asyncio
    "asyncio",
    "asyncio.events",
    "asyncio.selector_events",
    # tkinter (usually bundled but be explicit)
    "tkinter",
    "tkinter.ttk",
    "tkinter.scrolledtext",
    "tkinter.messagebox",
    # bridge packages
    "bridge",
    "bridge.anki_connect_client",
    "bridge.backend_client",
    "bridge.config",
    "bridge.duplicate_check",
    "bridge.importer",
    "bridge.note_type_setup",
    "bridge.poll_loop",
    "bridge.readiness",
    # bridge_app packages
    "bridge_app",
    "bridge_app.autostart",
    "bridge_app.config_manager",
    "bridge_app.gui",
    "bridge_app.logger_setup",
    "bridge_app.main",
    "bridge_app.self_test",
    # optional tray
    "pystray",
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    # Windows registry
    "winreg",
]

# ---------------------------------------------------------------------------
# Data files
# ---------------------------------------------------------------------------
datas = [
    # Include the shared package if needed
    (str(ROOT / "shared"), "shared"),
]

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
a = Analysis(
    [str(ROOT / "bridge_app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude heavy server-side deps not needed in the Bridge exe
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "alembic",
        "aiosqlite",
        "openai",
        # Test tooling
        "pytest",
        "pytest_asyncio",
        # Jupyter / IPython
        "IPython",
        "jupyter",
        "matplotlib",
        "numpy",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GermanAnkiHelperBridge",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # windowless GUI app — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon="bridge_app/assets/icon.ico",   # uncomment when you have an icon
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="GermanAnkiHelperBridge",
)
