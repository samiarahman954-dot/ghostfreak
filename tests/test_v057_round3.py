"""v0.12.57 — round 3 fixes."""
import datetime as dt
import time
import pathlib


def test_cors_locked_down():
    src = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    # No wildcard origin
    assert 'allow_origins=["*"]' not in src
    # Regex covers localhost + file:// + app://
    assert "allow_origin_regex" in src
    # Methods locked to known set, not wildcard
    assert '"GET", "POST", "PUT", "DELETE", "OPTIONS"' in src


def test_db_vacuum_cron_registered():
    srv = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert 'cron.register("db_vacuum"' in srv
    assert "job_db_vacuum" in srv
    from ghosttraffic.scheduler.maintenance import job_db_vacuum
    assert callable(job_db_vacuum)


def test_db_vacuum_runs_without_error(tmp_path, monkeypatch):
    """Smoke test — VACUUM should not crash on a tiny empty DB."""
    import asyncio
    import sqlalchemy as sa
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    url = f"sqlite:///{tmp_path}/t.db"
    monkeypatch.setenv("DATABASE_URL", url)
    from ghosttraffic.db import session as dbs
    # Force recreate the engine with the new URL
    engine = sa.create_engine(url)
    dbs._engine = engine
    from ghosttraffic.config import settings
    settings.database_url = url
    with engine.begin() as c:
        c.exec_driver_sql("CREATE TABLE t (x INT)")
        c.exec_driver_sql("INSERT INTO t VALUES (1), (2), (3)")
    from ghosttraffic.scheduler.maintenance import job_db_vacuum
    # Must complete without raising
    asyncio.run(job_db_vacuum())


def test_rate_limit_allows_under_quota():
    from ghosttraffic.api.rate_limit import rate_limit, _reset_for_tests
    from fastapi import Request
    from starlette.datastructures import Address
    _reset_for_tests()
    dep = rate_limit("test.ok", max_calls=5, window_s=60)

    class _R:
        client = Address("127.0.0.1", 50000)
    r = _R()
    for _ in range(5):
        dep(r)  # all 5 succeed


def test_rate_limit_blocks_over_quota():
    from ghosttraffic.api.rate_limit import rate_limit, _reset_for_tests
    from fastapi import HTTPException
    from starlette.datastructures import Address
    _reset_for_tests()
    dep = rate_limit("test.block", max_calls=3, window_s=60)

    class _R:
        client = Address("127.0.0.1", 50001)
    r = _R()
    for _ in range(3):
        dep(r)
    # 4th call: 429
    try:
        dep(r)
    except HTTPException as e:
        assert e.status_code == 429
        assert "Retry-After" in e.headers
        return
    raise AssertionError("rate limit did not trigger")


def test_adsterra_sync_status_initial():
    from ghosttraffic.metrics.adsterra import _SyncStatus
    s = _SyncStatus()
    snap = s.snapshot()
    assert snap["healthy"] is False
    assert snap["last_ok_at"] is None
    assert snap["consecutive_fails"] == 0


def test_adsterra_sync_status_ok_then_fail():
    from ghosttraffic.metrics.adsterra import _SyncStatus
    s = _SyncStatus()
    s.mark_ok(items=42)
    snap = s.snapshot()
    assert snap["healthy"] is True
    assert snap["last_ok_items"] == 42
    assert snap["consecutive_fails"] == 0
    s.mark_fail("connection timeout")
    snap = s.snapshot()
    assert snap["healthy"] is False
    assert snap["consecutive_fails"] == 1
    assert "timeout" in snap["last_fail_reason"]
    s.mark_fail("500")
    assert s.snapshot()["consecutive_fails"] == 2
    s.mark_ok(items=10)
    assert s.snapshot()["consecutive_fails"] == 0


def test_adsterra_status_endpoint_route_registered():
    src = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert '/adsterra/sync-status' in src
    assert "adsterra_sync_status" in src
