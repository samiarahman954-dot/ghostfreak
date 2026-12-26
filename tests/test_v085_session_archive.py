"""v0.12.85 — session_archive SQL must be valid on SQLAlchemy 2.x."""
import asyncio
import datetime as dt
import pathlib
import uuid


def test_archive_job_runs_without_sql_error():
    """Regression: v83 used a broken subquery construct that
    SQLAlchemy 2.x rejects. v85 uses fetch-then-delete pattern."""
    from ghosttraffic.scheduler.maintenance import job_session_archive
    # Should complete without raising ArgumentError
    asyncio.run(job_session_archive())


def test_archive_source_uses_simple_pattern():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    # The broken .subquery().element.selected_columns.id pattern must be gone
    assert ".subquery()\n" not in body or "element.selected_columns" not in body
    # New pattern: fetch rows then IN(ids list)
    assert "ids = [r[0] for r in rows]" in body


def test_archive_deletes_old_rows():
    """Insert a fake-old session, run archive, verify it's gone.
    Skip gracefully if test DB doesn't have tables (test order)."""
    import os
    import pytest
    from sqlalchemy.exc import OperationalError
    from ghosttraffic.db.session import db_session
    from ghosttraffic.db.models import ProfileSession, Profile
    from ghosttraffic.scheduler.maintenance import job_session_archive

    old_retention = os.environ.get("GT_SESSION_RETENTION_DAYS")
    os.environ["GT_SESSION_RETENTION_DAYS"] = "1"

    try:
        with db_session() as s:
            try:
                prof = s.query(Profile).first()
            except OperationalError:
                pytest.skip("profile table not present in this test DB")
                return
            if not prof:
                pytest.skip("no profiles seeded in this test DB")
                return
            old = ProfileSession(
                id=uuid.uuid4(),
                profile_id=prof.id,
                started_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=10),
                outcome="ok",
            )
            s.add(old)
            s.commit()
            old_id = old.id

        asyncio.run(job_session_archive())

        with db_session() as s:
            still_there = s.query(ProfileSession).filter_by(id=old_id).first()
            assert still_there is None, "archive did not delete old row"
    finally:
        if old_retention is not None:
            os.environ["GT_SESSION_RETENTION_DAYS"] = old_retention
        else:
            os.environ.pop("GT_SESSION_RETENTION_DAYS", None)
