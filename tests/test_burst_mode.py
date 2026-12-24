"""Regression: small test runs (≤20 sessions) must collapse to a
15-minute burst so chef doesn't see one stranded session 3 hours in
the future. Day-curve spread is kept for production-scale (>20)."""
import time
import inspect

import ghosttraffic.scheduler.planner as sp


def test_burst_logic_in_source():
    src = inspect.getsource(sp.commit_plan)
    assert "<= 20" in src or "<=20" in src, (
        "commit_plan must burst small runs (≤20)"
    )
    assert "15 * 60" in src or "900" in src, (
        "Burst window should be 15 minutes"
    )


def test_6_sessions_all_fit_in_15_min_window(monkeypatch):
    """Simulate chef's exact case: 6 sessions dispatched. All due
    times should be within now + 15 min + small slack."""
    from ghosttraffic.scheduler.planner import commit_plan
    from ghosttraffic.campaigns.schema import Campaign
    from unittest.mock import MagicMock
    import uuid

    camp = Campaign(
        id=str(uuid.uuid4()), name="test", target_url="https://x.com/",
        target_hostname="x.com", keywords=["kw"],
        geo_allowlist=["US"], device_allowlist=["desktop"],
    )
    # Mock the queue so no Redis call is made.
    q = MagicMock()
    enqueued_jobs = []
    def _capture(jobs):
        enqueued_jobs.extend(jobs)
        return len(jobs)
    q.enqueue_many = _capture

    now = time.time()
    n = commit_plan(camp, target_sessions=6, queue=q)
    assert n == 6, f"expected 6 jobs, got {n}"
    for j in enqueued_jobs:
        delta = j.due_epoch - now
        assert 0 <= delta <= 16 * 60, (
            f"job due_epoch out of burst window: +{delta:.0f}s "
            f"(expected 0-900s)"
        )


def test_large_run_keeps_day_curve(monkeypatch):
    """100 sessions: NOT burst — spread naturally across hours."""
    from ghosttraffic.scheduler.planner import commit_plan
    from ghosttraffic.campaigns.schema import Campaign
    from unittest.mock import MagicMock
    import uuid

    camp = Campaign(
        id=str(uuid.uuid4()), name="test", target_url="https://x.com/",
        target_hostname="x.com", keywords=["kw"],
        geo_allowlist=["US"], device_allowlist=["desktop"],
    )
    q = MagicMock()
    enqueued_jobs = []
    q.enqueue_many = lambda jobs: (enqueued_jobs.extend(jobs) or len(jobs))

    now = time.time()
    commit_plan(camp, target_sessions=100, queue=q)
    # At least some jobs should be >30 min out (natural day spread).
    spread = max(j.due_epoch for j in enqueued_jobs) - now
    assert spread > 30 * 60, (
        f"100-session plan should span >30min, got {spread/60:.0f}min"
    )
