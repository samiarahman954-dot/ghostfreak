"""v0.12.96 — warmup + referrer_chain settle before returning."""
import pathlib


def test_warmup_settles_after_last_decoy():
    body = pathlib.Path("src/ghosttraffic/journeys/warmup.py").read_text(encoding="utf-8")
    # Must call wait_for_load_state at loop exit
    assert "wait_for_load_state" in body
    # Must call window.stop() belt-and-braces
    assert "window.stop()" in body
    # Must mention the chef-observed race
    assert "weather.com" in body or "interrupted" in body.lower()


def test_referrer_chain_settles_after_last_hop():
    body = pathlib.Path("src/ghosttraffic/journeys/referrer_chain.py").read_text(encoding="utf-8")
    assert "wait_for_load_state" in body
    assert "window.stop()" in body
    assert "walked" in body


def test_warmup_still_increments_done_counter():
    body = pathlib.Path("src/ghosttraffic/journeys/warmup.py").read_text(encoding="utf-8")
    assert "done += 1" in body
    assert "return done" in body


def test_warmup_window_stop_only_fires_if_sites_visited():
    body = pathlib.Path("src/ghosttraffic/journeys/warmup.py").read_text(encoding="utf-8")
    # Wrap the settle block in `if done:` so pure-skip runs don't crash
    assert "if done:" in body


def test_referrer_chain_window_stop_only_after_actual_walk():
    body = pathlib.Path("src/ghosttraffic/journeys/referrer_chain.py").read_text(encoding="utf-8")
    assert "if walked:" in body


def test_warmup_settle_is_fail_safe():
    """Every settle call must be inside try/except so a flaky page
    doesn't crash the whole warmup return."""
    body = pathlib.Path("src/ghosttraffic/journeys/warmup.py").read_text(encoding="utf-8")
    # After "if done:" line, every await must be in try
    tail = body.split("if done:")[1][:800]
    # Should have at least 3 try blocks (load state, timeout, window.stop)
    assert tail.count("try:") >= 3


def test_warmup_import_still_clean():
    import sys
    sys.path.insert(0, "src")
    from ghosttraffic.journeys.warmup import browse_decoys
    assert callable(browse_decoys)


def test_referrer_chain_import_still_clean():
    import sys
    sys.path.insert(0, "src")
    from ghosttraffic.journeys.referrer_chain import walk_chain
    assert callable(walk_chain)
