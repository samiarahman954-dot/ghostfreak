# PyInstaller spec for the GhostTraffic backend.
# Produces ONE executable `ghosttraffic-backend(.exe)` that the Electron shell
# spawns at startup. All Python deps, Playwright hooks, SQLAlchemy drivers
# and templates are bundled in; chromium itself is downloaded on first run
# by the backend (lifespan hook in api/server.py).
#
# Build:   pyinstaller --clean --noconfirm build/backend.spec
# Output:  dist/ghosttraffic-backend/ghosttraffic-backend(.exe)
# Then:    copy that folder to ui/../dist-backend so electron-builder picks it up.

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all, collect_data_files, collect_submodules,
)

block_cipher = None

project_root = Path(SPECPATH).parent          # noqa: F821
src_dir = project_root / "src"

datas = []
binaries = []
hiddenimports = []

# Playwright: ships python glue + a driver subprocess. Pull everything so the
# bundled exe can import it and so Playwright's own registry files (browsers
# are downloaded separately) are included. tzdata ships the IANA timezone
# database that Python's zoneinfo needs on Windows — without it,
# ZoneInfo("America/New_York") raises ZoneInfoNotFoundError, which 500s the
# scheduler's day planner.
for pkg in ("playwright", "patchright", "greenlet", "tzdata", "curl_cffi"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

# SQLAlchemy dialects + alembic templates load by string → they look invisible
# to PyInstaller's static scanner. List them explicitly.
hiddenimports += [
    "sqlalchemy.dialects.sqlite",
    "sqlalchemy.dialects.postgresql",
    "sqlalchemy.dialects.postgresql.psycopg2",
    "sqlalchemy.ext.asyncio",
    "alembic.ddl.sqlite",
    "alembic.ddl.postgresql",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.lifespan.on",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "ghosttraffic.api.routes",
    "ghosttraffic.api.server",
]

# Everything under src/ghosttraffic needs to go in — collect submodules so a
# runtime dynamic import on entries/<name>.py still works after bundling.
sys.path.insert(0, str(src_dir))
hiddenimports += collect_submodules("ghosttraffic")

# Ship the YAML config next to the exe so the backend can read defaults.
# Also include env.py and script.py.mako templates that alembic imports by path.
datas += [
    (str(project_root / "config" / "default.yaml"), "config"),
    (str(project_root / "alembic.ini"), "."),
    (str(src_dir / "ghosttraffic" / "db" / "migrations"),
     "ghosttraffic/db/migrations"),
    (str(src_dir / "ghosttraffic" / "db" / "migrations"),
     "db/migrations"),
]

# Entry point: run uvicorn against our FastAPI app.
a = Analysis(
    [str(project_root / "build" / "backend_entry.py")],
    pathex=[str(src_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PIL.ImageQt"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ghosttraffic-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                       # UPX corrupts Playwright's node driver
    console=True,                    # keep stdout for Electron to log
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ghosttraffic-backend",
)
