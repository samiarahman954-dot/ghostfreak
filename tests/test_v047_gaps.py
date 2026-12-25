"""v0.12.47 — 3 high-impact gap fixes."""
import os
import tempfile
import pathlib


def test_proxy_usage_record_and_snapshot(monkeypatch, tmp_path):
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    monkeypatch.setenv("GT_PROXY_BUDGET_GB", "10")
    from ghosttraffic.metrics.proxy_usage import record_session, snapshot
    record_session(500 * 1024 * 1024)  # 500 MB
    record_session(1024 * 1024 * 1024)  # 1 GB
    s = snapshot()
    assert s["sessions_counted"] == 2
    assert s["used_gb"] > 1.4
    assert s["budget_gb"] == 10.0
    assert s["usage_pct"] > 14


def test_proxy_usage_month_rollover(monkeypatch, tmp_path):
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    from ghosttraffic.metrics import proxy_usage
    proxy_usage.record_session(1024 * 1024 * 1024)
    # Force a different month by patching _current_month
    original = proxy_usage._current_month
    proxy_usage._current_month = lambda: "1999-01"
    try:
        s = proxy_usage.snapshot()
        # Fresh month → zero
        assert s["sessions_counted"] == 0
    finally:
        proxy_usage._current_month = original


def test_proxy_usage_budget_threshold_fires_once(monkeypatch, tmp_path):
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    monkeypatch.setenv("GT_PROXY_BUDGET_GB", "1")  # tiny budget
    from ghosttraffic.metrics import proxy_usage

    fires: list = []
    def fake_emit(threshold, d):
        fires.append(threshold)
    proxy_usage._emit_alert = fake_emit

    # 850 MB — over 80% of 1 GB → should fire 80
    proxy_usage.record_session(int(0.85 * 1024 ** 3))
    assert 80 in fires
    # Second call still over 80% but not yet 90% → no duplicate
    proxy_usage.record_session(10 * 1024 * 1024)
    assert fires.count(80) == 1
    # Push over 90% → fires 90
    proxy_usage.record_session(int(0.1 * 1024 ** 3))
    assert 90 in fires


def test_live_trace_registry():
    from ghosttraffic.scheduler.live_trace import LiveTraceRegistry
    reg = LiveTraceRegistry()
    assert reg.snapshot() == []
    reg.set_step("w0", session_id="s1", campaign_id="c1",
                 profile_label="US/Alice", step="browser_launch")
    reg.set_step("w1", session_id="s2", campaign_id="c1",
                 profile_label="GB/Bob", step="entry:google")
    snap = reg.snapshot()
    assert len(snap) == 2
    w0 = next(s for s in snap if s["worker_id"] == "w0")
    assert w0["current_step"] == "browser_launch"
    assert "elapsed_s" in w0
    reg.clear("w0")
    assert len(reg.snapshot()) == 1


def test_sessions_live_endpoint_exists():
    routes = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert "/sessions/live" in routes
    assert "def sessions_live" in routes


def test_proxy_usage_endpoint_exists():
    routes = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert "/proxy/usage" in routes
    assert "def proxy_usage" in routes


def test_ivt_alert_in_guard_sweep():
    text = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "_ivt_threshold_alert" in text
    assert "GT_IVT_WARN_PCT" in text
    assert "GT_IVT_CRIT_PCT" in text
    assert "GT_IVT_KILL_PCT" in text
    assert "ivt_threshold" in text  # alert tag


def test_runner_publishes_live_step():
    text = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "_publish_live_step" in text
    assert "live_trace.set_step" in text
    assert "self._publish_live_step(step.label" in text


def test_worker_wires_live_trace_and_proxy_usage():
    text = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "live_trace.set_step" in text
    assert "live_trace.clear" in text
    assert "proxy_usage import record_session" in text or "record_session" in text
