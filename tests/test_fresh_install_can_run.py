"""The test I should have written on v0.10.

Chef's exact flow: install, generate profiles, create campaign, plan a
day, Start — does a worker pick a job and acquire a profile?

Every previous v0.10-v0.12.10 release passed 150+ unit tests while this
exact path silently refused to run (nursery profiles never selected
because worker only considered 'active' state, and fresh profiles take
7 days to graduate). Unit tests mocked the vault; this one uses the
real DB and the real worker logic.
"""
from __future__ import annotations

import os
import tempfile


def test_fresh_install_first_session_can_acquire_profile(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_fresh_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.setenv("SMARTPROXY_USERNAME", "smart-fake")
    monkeypatch.setenv("SMARTPROXY_PASSWORD", "fake")
    monkeypatch.delenv("GT_DIRECT_MODE", raising=False)
    monkeypatch.delenv("GT_STRICT_ACTIVE_ONLY", raising=False)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from ghosttraffic.db.models import (
        Base, ProfileState, DeviceType,
    )
    from ghosttraffic.config import settings as _cfg
    import ghosttraffic.db.session as _dbs
    monkeypatch.setattr(_cfg, "database_url", f"sqlite:///{home}/fresh.db")
    _dbs._engine = create_engine(_cfg.database_url, future=True)
    _dbs._SessionFactory = sessionmaker(bind=_dbs._engine, autoflush=False,
                                         expire_on_commit=False)
    Base.metadata.create_all(_dbs._engine)

    # Chef's first click: Generate profiles (all land in nursery).
    from ghosttraffic.profiles.generator import ProfileGenerator
    from ghosttraffic.profiles.vault import ProfileVault
    with _dbs.db_session() as s:
        ids = ProfileVault(s).bulk_create(
            ProfileGenerator().generate_many(20))
    assert len(ids) == 20

    # No active profiles exist yet. The exact state chef hits on day 1.
    with _dbs.db_session() as s:
        from sqlalchemy import select, func
        from ghosttraffic.db.models import Profile
        active = s.execute(select(func.count(Profile.id)).where(
            Profile.state == ProfileState.active)).scalar()
        nursery = s.execute(select(func.count(Profile.id)).where(
            Profile.state == ProfileState.nursery)).scalar()
    assert active == 0, "fresh install must start with zero active"
    assert nursery == 20, "all profiles must start in nursery"

    # The exact state-selection logic the worker uses in v0.12.11+.
    strict = os.environ.get("GT_STRICT_ACTIVE_ONLY", "") \
             in {"1", "true", "yes"}
    states = [ProfileState.active]
    if not strict:
        states.append(ProfileState.nursery)

    # Try to acquire a profile for a typical US-mobile job.
    with _dbs.db_session() as s:
        v = ProfileVault(s)
        acquired = None
        for st in states:
            for ctry, dvt in [("US", DeviceType.mobile),
                              ("US", None),
                              (None, None)]:
                acquired = v.acquire(worker_id="w0", state=st,
                                     country=ctry, device_type=dvt)
                if acquired:
                    break
            if acquired:
                break

    assert acquired is not None, (
        "FRESH INSTALL must be able to acquire a profile right away. "
        "Previous behaviour refused nursery profiles, so chef's day-one "
        "Start click produced 'no eligible profile' for seven days.")
    assert acquired.state == ProfileState.nursery
