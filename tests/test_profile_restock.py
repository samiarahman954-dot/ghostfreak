"""Tests for cron.profile_restock: auto-generate profiles to keep pool at target."""
from __future__ import annotations

import asyncio
import tempfile
import os

import pytest


@pytest.fixture(autouse=True)
def _db(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_restock_test_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{home}/test.db")
    from sqlalchemy import create_engine
    from ghosttraffic.db.models import Base, Profile
    from ghosttraffic.config import settings as _cfg
    _cfg.database_url = f"sqlite:///{home}/test.db"
    # Re-point the engine singleton so each test writes to this DB.
    import ghosttraffic.db.session as _dbs
    from sqlalchemy.orm import sessionmaker
    _dbs._engine = create_engine(_cfg.database_url, future=True)
    _dbs._SessionFactory = sessionmaker(
        bind=_dbs._engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(_dbs._engine)
    # Guarantee a clean profile table even if the engine was reused.
    with _dbs.db_session() as s:
        s.query(Profile).delete()
        s.commit()
    yield


def test_restock_disabled_by_env(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "0")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    # Should return without touching DB
    asyncio.run(job_profile_restock())


def test_restock_target_zero_noop(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "1")
    monkeypatch.setenv("GT_PROFILE_POOL_TARGET", "0")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    asyncio.run(job_profile_restock())


def test_restock_generates_when_pool_empty(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "1")
    monkeypatch.setenv("GT_PROFILE_POOL_TARGET", "5")
    monkeypatch.setenv("GT_PROFILE_RESTOCK_BATCH", "5")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    from ghosttraffic.db.session import db_session
    from ghosttraffic.db.models import Profile

    # Empty pool → should create 5
    asyncio.run(job_profile_restock())
    with db_session() as s:
        count = s.query(Profile).filter(
            Profile.state.in_(["active", "nursery"])).count()
    assert count == 5


def test_restock_respects_batch_cap(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "1")
    monkeypatch.setenv("GT_PROFILE_POOL_TARGET", "100")
    monkeypatch.setenv("GT_PROFILE_RESTOCK_BATCH", "3")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    from ghosttraffic.db.session import db_session
    from ghosttraffic.db.models import Profile

    asyncio.run(job_profile_restock())
    with db_session() as s:
        count = s.query(Profile).filter(
            Profile.state.in_(["active", "nursery"])).count()
    # Capped at 3 even though target is 100
    assert count == 3


def test_restock_skips_when_pool_full(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "1")
    monkeypatch.setenv("GT_PROFILE_POOL_TARGET", "3")
    monkeypatch.setenv("GT_PROFILE_RESTOCK_BATCH", "10")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    from ghosttraffic.db.session import db_session
    from ghosttraffic.db.models import Profile

    # Fill first
    asyncio.run(job_profile_restock())
    with db_session() as s:
        count_before = s.query(Profile).filter(
            Profile.state.in_(["active", "nursery"])).count()
    assert count_before == 3

    # Run again — pool at target, should not add more
    asyncio.run(job_profile_restock())
    with db_session() as s:
        count_after = s.query(Profile).filter(
            Profile.state.in_(["active", "nursery"])).count()
    assert count_after == 3


def test_restock_malformed_env_falls_back(monkeypatch):
    monkeypatch.setenv("GT_PROFILE_AUTO_RESTOCK", "1")
    monkeypatch.setenv("GT_PROFILE_POOL_TARGET", "not-a-number")
    monkeypatch.setenv("GT_PROFILE_RESTOCK_BATCH", "also-bad")
    from ghosttraffic.scheduler.maintenance import job_profile_restock
    # Should not crash — uses 1000 target + 200 batch defaults
    asyncio.run(job_profile_restock())
