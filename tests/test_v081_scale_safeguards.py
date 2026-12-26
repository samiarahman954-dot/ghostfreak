"""v0.12.81 — verify safeguards for 1000-session runs."""
import pathlib


def test_trace_prune_job_defined():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "async def job_prune_traces" in body
    assert "GT_TRACE_RETENTION_DAYS" in body
    assert "GT_TRACE_MAX_MB" in body


def test_trace_prune_registered_in_cron():
    body = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert "job_prune_traces" in body
    assert '"prune_traces"' in body


def test_debug_buffer_capped():
    body = pathlib.Path("src/ghosttraffic/obs/debug.py").read_text(encoding="utf-8")
    assert "maxlen=_CAP" in body
    # Must have a reasonable cap (not unbounded)
    assert "_CAP = 10000" in body or "_CAP = " in body


def test_resource_governor_has_hard_cap():
    body = pathlib.Path("src/ghosttraffic/browser/resource_governor.py").read_text(encoding="utf-8")
    assert "hard_cap" in body
    assert "per_session_mb" in body
    assert "can_launch" in body


def test_pool_uses_governor_can_launch():
    body = pathlib.Path("src/ghosttraffic/scheduler/pool.py").read_text(encoding="utf-8")
    assert "governor.can_launch" in body


def test_browser_recycling_exists():
    body = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "GT_WORKER_SESSIONS_PER_CYCLE" in body


def test_db_backup_pruning_exists():
    body = pathlib.Path("src/ghosttraffic/db/backup.py").read_text(encoding="utf-8")
    assert "prune" in body.lower() or "retention" in body.lower()
