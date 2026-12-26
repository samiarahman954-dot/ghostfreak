"""v0.12.83 Scale Fortress — infinite-load safeguards."""
import pathlib


def test_scale_indexes_migration():
    p = pathlib.Path("src/ghosttraffic/db/migrations/versions/0002_scale_indexes.py")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "ix_profile_sessions_started_at" in body
    assert "ix_profile_sessions_outcome" in body
    assert "ix_profile_sessions_campaign_started" in body


def test_outcome_indexed_in_model():
    body = pathlib.Path("src/ghosttraffic/db/models.py").read_text(encoding="utf-8")
    # outcome and started_at must be indexed for hot-path scans
    # at 50k+ sessions. Spot-check both inside the ProfileSession block.
    ps_block = body.split("class ProfileSession")[1].split("class ")[0]
    assert "started_at" in ps_block and "index=True" in ps_block
    assert "outcome: Mapped[str | None] = mapped_column(String(32), index=True)" in body


def test_session_archive_job():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "async def job_session_archive" in body
    assert "GT_SESSION_RETENTION_DAYS" in body
    assert "GT_SESSION_ARCHIVE_BATCH" in body


def test_session_archive_registered():
    body = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert "job_session_archive" in body
    assert '"session_archive"' in body


def test_planner_hard_cap():
    body = pathlib.Path("src/ghosttraffic/scheduler/planner.py").read_text(encoding="utf-8")
    assert "GT_DAILY_HARD_CAP" in body
    assert "target_sessions = hard_cap" in body or "hard_cap" in body


def test_planner_clamps_insane_count():
    """If chef asks for 50k, planner must not try to materialize 50k jobs."""
    import os
    os.environ["GT_DAILY_HARD_CAP"] = "100"
    try:
        from ghosttraffic.scheduler.planner import plan_day
        from ghosttraffic.campaigns.schema import Campaign
        c = Campaign(
            id="t1", name="test",
            target_url="https://example.com",
            target_hostname="example.com",
            smartlink_url="https://sl.example.com",
            geo_allowlist=["US"], device_allowlist=["desktop"],
            daily_sessions=50000, concurrency=4,
            view_only_mode=False,
        )
        jobs = plan_day(c, target_sessions=50000)
        # Must be clamped — 100 jobs at most
        assert len(jobs) <= 100, f"Got {len(jobs)} jobs — hard cap not enforced"
    finally:
        del os.environ["GT_DAILY_HARD_CAP"]
