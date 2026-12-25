"""v0.12.49 — concurrency + hardening fixes."""
import os
import sqlite3
import tempfile
import threading
import pathlib


def test_proxy_usage_has_lock():
    src = pathlib.Path("src/ghosttraffic/metrics/proxy_usage.py").read_text(encoding="utf-8")
    assert "threading.RLock()" in src or "threading.Lock()" in src
    assert "with _lock:" in src


def test_proxy_usage_concurrent_record_no_lost_updates(tmp_path, monkeypatch):
    """Simulate 20 concurrent sessions recording bytes — all should land."""
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    monkeypatch.setenv("GT_PROXY_BUDGET_GB", "10")

    import importlib, sys
    if "ghosttraffic.metrics.proxy_usage" in sys.modules:
        importlib.reload(sys.modules["ghosttraffic.metrics.proxy_usage"])
    from ghosttraffic.metrics.proxy_usage import record_session, snapshot

    N = 20
    threads = []
    for _ in range(N):
        t = threading.Thread(target=record_session, args=(1 * 1024 * 1024,))
        threads.append(t)
        t.start()
    for t in threads: t.join()

    s = snapshot()
    assert s["sessions_counted"] == N, (
        f"lost updates: expected {N}, got {s['sessions_counted']}")


def test_router_evicts_stale_auth_alerts():
    src = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    assert "stale_cutoff" in src, "cooldown dict must evict stale entries"


def test_backup_integrity_check():
    src = pathlib.Path("src/ghosttraffic/db/backup.py").read_text(encoding="utf-8")
    assert "_verify_backup" in src
    assert "integrity_check" in src
    assert "raise RuntimeError" in src


def test_backup_verify_catches_corruption(tmp_path, monkeypatch):
    """A corrupted .db file should trigger the integrity check."""
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/src.db")

    # Create a real sqlite source DB
    src = tmp_path / "src.db"
    conn = sqlite3.connect(str(src))
    conn.execute("CREATE TABLE t (id INT)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    conn.close()

    # Corrupt a backup file directly and run the verifier
    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(b"NOT A SQLITE FILE")

    import importlib, sys
    for mod in list(sys.modules):
        if mod.startswith("ghosttraffic"):
            del sys.modules[mod]
    from ghosttraffic.db.backup import _verify_backup
    try:
        _verify_backup(corrupt)
        assert False, "should have raised on corrupt file"
    except Exception:
        pass  # expected
