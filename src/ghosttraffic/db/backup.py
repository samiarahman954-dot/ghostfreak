"""SQLite backup helper.

Called by the cron runner once a day (configurable) to copy the
ghosttraffic.db to a timestamped file under GT_HOME/backups/. Keeps the
most recent N copies (default 7 = one week of daily backups) and prunes
older ones.

Postgres users should use pg_dump instead — this is a no-op on non-SQLite
DBs. The check is by database_url prefix."""
from __future__ import annotations

import logging
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from ghosttraffic.config import settings

log = logging.getLogger(__name__)


def _home() -> Path:
    h = os.environ.get("GT_HOME") or os.environ.get("GT_DATA_DIR")
    if h:
        return Path(h)
    return Path.home() / ".ghosttraffic"


def _backup_dir() -> Path:
    d = _home() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _retention() -> int:
    v = os.environ.get("GT_BACKUP_RETENTION", "7")
    return max(1, int(v)) if v.isdigit() else 7


def _is_sqlite() -> bool:
    return settings.database_url.startswith("sqlite")


def _db_path() -> Path | None:
    url = settings.database_url
    if not url.startswith("sqlite"):
        return None
    # sqlite:///C:\path\to.db  or  sqlite:////abs/path.db
    path = url.split("///", 1)[-1]
    return Path(path)


def make_backup() -> Path | None:
    if not _is_sqlite():
        log.info("backup: non-sqlite DB, skipping")
        return None
    src = _db_path()
    if not src or not src.exists():
        log.warning("backup: db file not found at %s", src)
        return None
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    dst = _backup_dir() / f"ghosttraffic-{ts}.db"
    # Use SQLite's online backup API instead of shutil.copy. On Windows the
    # live DB file is held with FILE_SHARE_READ only by SQLAlchemy's engine
    # and shutil.copy2 hits PermissionError(13). The online backup API uses
    # the same connection pool semantics and is safe to call while the DB
    # is open.
    conn_src = sqlite3.connect(str(src))
    try:
        conn_dst = sqlite3.connect(str(dst))
        try:
            conn_src.backup(conn_dst)
        finally:
            conn_dst.close()
    finally:
        conn_src.close()
    log.info("backup: wrote %s (%d bytes)", dst.name, dst.stat().st_size)
    _prune()
    return dst


def _prune() -> None:
    keep = _retention()
    files = sorted(_backup_dir().glob("ghosttraffic-*.db"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[keep:]:
        try:
            old.unlink()
            log.info("backup: pruned %s", old.name)
        except OSError:
            pass


def list_backups() -> list[dict]:
    out = []
    for p in sorted(_backup_dir().glob("ghosttraffic-*.db"),
                    key=lambda p: p.stat().st_mtime, reverse=True):
        st = p.stat()
        out.append({"name": p.name, "size": st.st_size,
                    "modified": st.st_mtime})
    return out
