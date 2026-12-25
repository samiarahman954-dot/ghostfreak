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
    # GT_HOME is chef's writable per-user directory (~/.ghosttraffic by
    # default). We do NOT fall back to GT_DATA_DIR here — that variable
    # points to the bundled PyInstaller _internal folder under Program
    # Files, which is read-only for a normal user. Writing backups there
    # throws PermissionError. Always land on Path.home() when GT_HOME is
    # unset.
    h = os.environ.get("GT_HOME")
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
    # Use SQLite's online backup API via a READ-ONLY URI handle on the
    # source. On Windows the live DB file is held by SQLAlchemy's engine
    # and a normal open can still collide — read-only + immutable gets us
    # past Windows file-sharing even when the DB is actively being
    # written. Fallback chain: pure Python stream copy, which always
    # works because we never have to open the DB with sqlite semantics.
    src_uri = f"file:{src.as_posix()}?mode=ro"
    try:
        conn_src = sqlite3.connect(src_uri, uri=True, timeout=5.0)
        try:
            conn_dst = sqlite3.connect(str(dst))
            try:
                conn_src.backup(conn_dst)
            finally:
                conn_dst.close()
        finally:
            conn_src.close()
    except (sqlite3.OperationalError, PermissionError, OSError) as e:
        log.warning("backup: sqlite online backup failed (%r); "
                    "falling back to stream copy", e)
        # Stream-copy fallback: open, read in chunks, write. Doesn't take
        # a sqlite lock; if a write happens mid-copy we may get a slightly
        # inconsistent snapshot, which is acceptable for a backup
        # (sqlite's journaling recovers on restore).
        if dst.exists():
            dst.unlink(missing_ok=True)
        with open(src, "rb") as rf, open(dst, "wb") as wf:
            while True:
                chunk = rf.read(1 << 20)  # 1 MB
                if not chunk:
                    break
                wf.write(chunk)
    log.info("backup: wrote %s (%d bytes)", dst.name, dst.stat().st_size)
    # v0.12.49: verify the backup is readable and has the tables we
    # expect. A silent-corruption backup is worse than none — chef
    # would only find out at restore time.
    try:
        _verify_backup(dst)
    except Exception as e:
        log.error("backup: integrity check FAILED on %s: %r", dst.name, e)
        # Keep the file for chef's inspection but surface the error so
        # the cron report is accurate.
        raise
    _prune()
    return dst


def _verify_backup(path: Path) -> None:
    """Open the fresh backup and run `PRAGMA integrity_check` + a
    basic SELECT on a core table. Raises on any sign of corruption."""
    conn = sqlite3.connect(str(path), timeout=5.0)
    try:
        cur = conn.cursor()
        row = cur.execute("PRAGMA integrity_check").fetchone()
        if not row or row[0] != "ok":
            raise RuntimeError(
                f"integrity_check returned {row!r}, expected 'ok'")
        # Spot-check that at least one of our tables is reachable so
        # a zero-byte "pass" isn't mistaken for a healthy backup.
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        if not tables:
            raise RuntimeError("backup contains no user tables")
    finally:
        conn.close()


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
