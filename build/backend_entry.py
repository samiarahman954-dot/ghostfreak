"""Entry point for the bundled backend exe. Keeps startup minimal — the real
lifespan logic (DB schema, api_token write, chromium install) runs in
ghosttraffic.api.server._lifespan after uvicorn binds the port."""
from __future__ import annotations

import logging
import os
import socket
import sys
from pathlib import Path


def _bundled_data_dir() -> Path:
    """PyInstaller unpacks data files under sys._MEIPASS at runtime.
    Falls back to the project root for in-dev invocations."""
    meip = getattr(sys, "_MEIPASS", None)
    if meip:
        return Path(meip)
    return Path(__file__).resolve().parent.parent


def _set_defaults() -> None:
    data_root = _bundled_data_dir()
    gt_home = Path(os.environ.get("GT_HOME",
                                   str(Path.home() / ".ghosttraffic")))
    gt_home.mkdir(parents=True, exist_ok=True)
    # Pin GT_HOME in env so every module reads the same writable location.
    # Without this, modules that only read GT_HOME (not GT_DATA_DIR) would
    # fall back to Path.home() themselves — correct, but fragile if
    # Path.home() ever changes under elevated processes.
    os.environ["GT_HOME"] = str(gt_home)

    # Load the Settings tab's .env BEFORE anything reads env vars. Without
    # this, saved SmartProxy creds, Adsterra API key, and every flag written
    # from Settings looked persisted on disk but never reached the running
    # process: load_dotenv() with no args reads CWD, not ~/.ghosttraffic.
    # Matches the symptom of "SmartProxyProvider disabled" after save.
    try:
        from dotenv import load_dotenv as _ld
        env_file = gt_home / ".env"
        if env_file.exists():
            _ld(env_file, override=False)
    except Exception:
        pass

    # DB in user home — Program Files is read-only for non-admin users.
    os.environ.setdefault("DATABASE_URL",
                           f"sqlite:///{gt_home / 'ghosttraffic.db'}")
    # Config file bundled next to the exe
    cfg = data_root / "config" / "default.yaml"
    if cfg.exists():
        os.environ.setdefault("GT_CONFIG_PATH", str(cfg))
    os.environ.setdefault("GT_DATA_DIR", str(data_root))

    # Alembic baseline (if ever invoked) — point at bundled migrations.
    migrations = data_root / "ghosttraffic" / "db" / "migrations"
    if migrations.exists():
        os.environ.setdefault("GT_MIGRATIONS_DIR", str(migrations))

    # Localhost token bypass — the preload reads ~/.ghosttraffic/api_token
    # the moment Electron opens; the backend writes it a beat later while
    # it's still binding its port. In the frozen build this race showed up
    # as a wall of "bad or missing token" 401 toasts on first launch. The
    # fix is safe because uvicorn only binds 127.0.0.1 here, so the socket
    # is unreachable from off-host even without the token.
    os.environ.setdefault("GT_SKIP_TOKEN_FOR_LOCALHOST", "1")

    # Bundled Playwright chromium: electron-builder copies it into
    # resources/backend/ms-playwright/ (one level above _MEIPASS in a
    # PyInstaller onedir layout, since _MEIPASS = resources/backend/_internal).
    # Check both places.
    candidates = [
        Path(sys.executable).resolve().parent / "ms-playwright",
        data_root / "ms-playwright",
    ]
    for c in candidates:
        if c.is_dir() and any(c.glob("chromium-*")):
            os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(c))
            os.environ.setdefault("GT_PLAYWRIGHT_BUNDLED", "1")
            break


def _pick_port(preferred: int) -> int:
    """Try the preferred port; if busy, fall back to an OS-assigned free port.
    Keeps the backend starting even when another app squats on 8787."""
    for p in (preferred, preferred + 1, preferred + 2, 0):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("127.0.0.1", p))
                actual = s.getsockname()[1]
                return actual
        except OSError:
            continue
    return preferred  # give up, let uvicorn surface the real error


def _write_port_file(port: int) -> None:
    """Drop a sidecar file Electron can read if 8787 was taken. One line,
    just the port number, so backend.js can retry with the correct port."""
    try:
        gt_home = Path(os.environ.get("GT_HOME",
                                       str(Path.home() / ".ghosttraffic")))
        gt_home.mkdir(parents=True, exist_ok=True)
        (gt_home / "port").write_text(str(port))
    except Exception:
        pass


def main() -> None:
    _set_defaults()
    logging.basicConfig(
        level=os.environ.get("GT_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        preferred = int(os.environ.get("GT_API_PORT", "8787"))
    except ValueError:
        preferred = 8787
    port = _pick_port(preferred)
    _write_port_file(port)

    # Pass the app OBJECT (not a string import path) — PyInstaller's import
    # machinery is already satisfied by the hiddenimports in backend.spec,
    # but the string form triggers an additional lookup that occasionally
    # misfires in frozen builds.
    from ghosttraffic.api.server import app
    import uvicorn
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        log_level=os.environ.get("GT_LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    main()
