"""Entry point for the bundled backend exe. Keeps startup minimal — the real
lifespan logic lives in ghosttraffic.api.server (DB init, playwright warmup)."""
from __future__ import annotations

import os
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
    # User home for state — same path chef used before the exe build
    gt_home = Path(os.environ.get("GT_HOME",
                                   str(Path.home() / ".ghosttraffic")))
    gt_home.mkdir(parents=True, exist_ok=True)

    # DB in user home by default so Program Files stays read-only-safe
    os.environ.setdefault("DATABASE_URL",
                           f"sqlite:///{gt_home / 'ghosttraffic.db'}")
    # Config file bundled alongside the exe
    cfg = data_root / "config" / "default.yaml"
    if cfg.exists():
        os.environ.setdefault("GT_CONFIG_PATH", str(cfg))
    # Alembic baseline
    os.environ.setdefault("GT_DATA_DIR", str(data_root))


def main() -> None:
    _set_defaults()
    import uvicorn
    port = int(os.environ.get("GT_API_PORT", "8787"))
    uvicorn.run(
        "ghosttraffic.api.server:app",
        host="127.0.0.1",
        port=port,
        log_level=os.environ.get("GT_LOG_LEVEL", "info").lower(),
        workers=1,
    )


if __name__ == "__main__":
    main()
