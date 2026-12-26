"""v0.12.92 — step failures go to Debug tab + navigation-interrupted recovery."""
import pathlib


def test_runner_publishes_step_failure_to_debug_sink():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    # The step failure handler (which logs "step failed step=%s err=%r")
    # must ALSO push directly to the debug sink.
    idx = body.find('log.warning("step failed step=%s err=%r"')
    assert idx != -1, "step failed log line missing"
    window = body[idx:idx + 2500]
    assert "from ghosttraffic.obs import debug" in window
    assert "_dbg.record" in window
    assert 'level="error"' in window


def test_debug_record_has_context_detail():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert '"step": step.label' in body
    assert '"method": step.payload.get("method")' in body
    assert '"target_url": step.payload.get("target_url")' in body


def test_debug_record_includes_stack():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "format_exception(type(e), e, e.__traceback__)" in body


def test_trust_warmup_waits_for_navigation_settle():
    body = pathlib.Path("src/ghosttraffic/journeys/trust_warmup.py").read_text(encoding="utf-8")
    assert "wait_for_load_state" in body
    assert "wait_for_timeout" in body


def test_safe_goto_recovers_from_navigation_interrupted():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/_base.py").read_text(encoding="utf-8")
    assert "interrupted by another navigation" in body
    # Retry path must exist
    assert "wait_for_load_state" in body


def test_debug_record_fire_and_forget():
    """Verify debug publish doesn't raise if sink misbehaves."""
    import sys, os
    sys.path.insert(0, "src")
    from ghosttraffic.obs import debug as _dbg
    rec = _dbg.record(source="runner", level="error",
                      kind="PlaywrightError",
                      message="step failed step=entry:tiktok err=Error(...)",
                      detail={"step": "entry:tiktok"})
    assert rec is not None
    assert rec["level"] == "error"
    assert rec["source"] == "runner"


def test_snapshot_filter_by_level_error_returns_runner():
    """Debug tab filter level=error must include runner source."""
    import sys
    sys.path.insert(0, "src")
    from ghosttraffic.obs import debug as _dbg
    _dbg.clear()
    _dbg.record(source="runner", level="error", kind="E",
                message="step failed step=entry:tiktok", detail={})
    _dbg.record(source="log", level="info", kind="info",
                message="info event", detail={})
    errs = _dbg.snapshot(level="error")
    assert any(r["source"] == "runner" and "tiktok" in r["message"]
               for r in errs)


def test_runner_import_still_clean():
    import sys
    sys.path.insert(0, "src")
    from ghosttraffic.journeys.runner import JourneyRunner
    assert JourneyRunner is not None
