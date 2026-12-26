"""v0.12.98 — ERR_TUNNEL_CONNECTION_FAILED + proxy transient retry."""
import pathlib
import sys
sys.path.insert(0, "src")


def test_safe_goto_handles_err_tunnel():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/_base.py").read_text(encoding="utf-8")
    assert "ERR_TUNNEL_CONNECTION_FAILED" in body
    assert "ERR_PROXY_CONNECTION_FAILED" in body
    assert "ERR_CONNECTION_RESET" in body
    # Retry loop
    assert "for attempt in (1, 2)" in body or "for _ in range(2)" in body


def test_safe_goto_backoff_between_retries():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/_base.py").read_text(encoding="utf-8")
    assert "_aio.sleep(0.8 * attempt)" in body or "sleep(" in body


def test_runner_initial_entry_wrapped_in_try():
    """Initial entry call must catch exceptions so transient errors
    trigger the retry chain instead of aborting."""
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "initial entry" in body.lower()
    assert "except Exception as _entry_err" in body


def test_runner_retry_loop_catches_per_alt():
    """Per-retry-alt calls must catch exceptions so one bad alt doesn't
    fail the whole entry step."""
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "except Exception as _e" in body
    assert "entry retry" in body.lower()


def test_runner_updates_step_label_on_retry_success():
    """When a retry alt succeeds, step.label must update so the next
    failure's error message reflects the method that actually ran."""
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "step.label = f\"entry:{alt}\"" in body


def test_transient_net_errors_list_complete():
    """Make sure we cover the common SmartProxy/upstream tunnel errors."""
    body = pathlib.Path("src/ghosttraffic/journeys/entries/_base.py").read_text(encoding="utf-8")
    required = [
        "ERR_TUNNEL_CONNECTION_FAILED",  # proxy auth / cert issue
        "ERR_PROXY_CONNECTION_FAILED",   # proxy DNS / reach
        "ERR_CONNECTION_RESET",          # mid-stream reset
        "ERR_CONNECTION_CLOSED",         # abrupt close
        "ERR_EMPTY_RESPONSE",            # upstream silent close
        "ERR_SOCKS_CONNECTION_FAILED",   # SOCKS variant
        "ERR_NAME_NOT_RESOLVED",         # DNS failure
        "ERR_TIMED_OUT",                 # upstream timeout
    ]
    for code in required:
        assert code in body, f"{code} missing from transient list"


def test_imports_still_resolve():
    import importlib
    import sys
    sys.path.insert(0, "src")
    mod = importlib.import_module("ghosttraffic.journeys.entries._base")
    assert hasattr(mod, "safe_goto")
    mod2 = importlib.import_module("ghosttraffic.journeys.runner")
    assert hasattr(mod2, "JourneyRunner")
