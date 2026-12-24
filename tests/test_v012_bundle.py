"""Smoke tests for v0.12.0 long-term stability bundle."""
from __future__ import annotations

import asyncio
import tempfile
import os

import pytest


@pytest.fixture(autouse=True)
def _db(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_v012_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{home}/test.db")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from ghosttraffic.db.models import Base
    from ghosttraffic.config import settings as _cfg
    # monkeypatch so the URL is restored after the test — otherwise
    # the next test's test_db_backup_non_sqlite_noop (which also
    # monkeypatches it) can inherit a sqlite URL from here.
    monkeypatch.setattr(_cfg, "database_url", f"sqlite:///{home}/test.db")
    import ghosttraffic.db.session as _dbs
    _dbs._engine = create_engine(_cfg.database_url, future=True)
    _dbs._SessionFactory = sessionmaker(
        bind=_dbs._engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(_dbs._engine)
    yield


def test_weekly_report_empty_db_no_crash(monkeypatch):
    """Zero sessions in last 7d → logs, doesn't raise."""
    from ghosttraffic.scheduler.maintenance import job_weekly_report
    # No sink configured → falls through to log message
    asyncio.run(job_weekly_report())  # must not raise


def test_export_bundle_basic():
    """GET /export returns a well-formed bundle even with empty DB."""
    from ghosttraffic.api.portability import export_bundle
    resp = export_bundle()
    import json
    body = json.loads(resp.body)
    assert body["version"] == "1"
    assert "exported_at" in body
    assert isinstance(body["settings"], dict)
    assert isinstance(body["campaigns"], list)
    assert isinstance(body["profiles"], list)


def test_worker_recycle_env_parses(monkeypatch):
    """GT_WORKER_SESSIONS_PER_CYCLE env is read by Worker.__init__."""
    monkeypatch.setenv("GT_WORKER_SESSIONS_PER_CYCLE", "50")
    from ghosttraffic.scheduler.worker import Worker
    w = Worker(worker_id="test")
    assert w.sessions_per_cycle == 50


def test_worker_recycle_env_malformed_falls_back(monkeypatch):
    monkeypatch.setenv("GT_WORKER_SESSIONS_PER_CYCLE", "garbage")
    from ghosttraffic.scheduler.worker import Worker
    w = Worker(worker_id="test")
    assert w.sessions_per_cycle == 100


def test_worker_recycle_zero_disables(monkeypatch):
    monkeypatch.setenv("GT_WORKER_SESSIONS_PER_CYCLE", "0")
    from ghosttraffic.scheduler.worker import Worker
    w = Worker(worker_id="test")
    assert w.sessions_per_cycle == 0


def test_import_bundle_malformed_json_rejects():
    """Malformed JSON upload → 400, not 500."""
    from ghosttraffic.api.portability import import_bundle
    from fastapi import HTTPException
    from io import BytesIO
    from unittest.mock import MagicMock
    upload = MagicMock()
    upload.read = _async_val(b"{not valid json")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(import_bundle(upload))
    assert exc.value.status_code == 400


def _async_val(v):
    async def _f(): return v
    return _f


def test_backup_home_ignores_gt_data_dir(monkeypatch, tmp_path):
    """Regression for the 'Access is denied' crash: _home() must NEVER
    fall back to GT_DATA_DIR (which points to the read-only PyInstaller
    _internal folder in the installed build)."""
    monkeypatch.delenv("GT_HOME", raising=False)
    monkeypatch.setenv("GT_DATA_DIR", str(tmp_path / "program_files_readonly"))
    from ghosttraffic.db import backup
    home = backup._home()
    assert "program_files_readonly" not in str(home)


def test_all_cron_jobs_run_without_import_error(monkeypatch, tmp_path):
    """Regression for the ImportError in cron.guard_sweep: every cron
    job must actually execute (even if it no-ops) without a top-level
    import error, so chef never sees a silent daily/hourly crash."""
    import asyncio
    from ghosttraffic.scheduler.maintenance import (
        job_housekeep, job_guard_sweep, job_db_backup,
        job_age_nursery, job_profile_restock, job_weekly_report
    )
    # guard_sweep returns early without ADSTERRA_API_KEY; the import
    # error would still fire on the `from ... import` line, so this
    # catches regressions regardless of key presence.
    monkeypatch.delenv("ADSTERRA_API_KEY", raising=False)
    for job in (job_housekeep, job_guard_sweep, job_db_backup,
                job_age_nursery, job_profile_restock, job_weekly_report):
        asyncio.run(job())
