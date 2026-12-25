"""v0.12.48 — 3 production-critical fixes."""
import pathlib


def test_sqlite_wal_configured():
    src = pathlib.Path("src/ghosttraffic/db/session.py").read_text(encoding="utf-8")
    assert "PRAGMA journal_mode=WAL" in src, (
        "SQLite WAL mode must be enabled for concurrency safety"
    )
    assert "PRAGMA busy_timeout" in src, (
        "SQLite busy_timeout must be set to handle brief locks"
    )
    assert "PRAGMA synchronous=NORMAL" in src, (
        "WAL-safe synchronous mode must be configured"
    )


def test_session_timeout_wired():
    src = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "GT_SESSION_TIMEOUT_S" in src
    assert "asyncio.wait_for" in src
    assert "session_timeout_" in src


def test_proxy_auth_alert_wired():
    src = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    assert "_maybe_alert_proxy_auth" in src
    assert "auth_markers" in src
    assert "proxy_auth_fail" in src
    assert "AUTH_ALERT_COOLDOWN_S" in src


def test_wal_pragmas_live():
    """Verify PRAGMAs actually apply when connection opens."""
    import os, tempfile
    tmpdir = tempfile.mkdtemp()
    db_path = os.path.join(tmpdir, "test.db")
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ["GT_HOME"] = tmpdir

    # Re-import session module with new URL
    import importlib, sys
    for mod in list(sys.modules):
        if mod.startswith("ghosttraffic"):
            del sys.modules[mod]
    from ghosttraffic.db.session import get_engine
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.exec_driver_sql("PRAGMA journal_mode").fetchone()
        assert result[0].lower() == "wal", f"journal mode is {result[0]}"
        result = conn.exec_driver_sql("PRAGMA busy_timeout").fetchone()
        assert result[0] == 5000, f"busy_timeout is {result[0]}"
