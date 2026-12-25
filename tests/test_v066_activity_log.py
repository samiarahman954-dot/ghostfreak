"""v0.12.66 — comprehensive activity/lifecycle logging."""
import pathlib


def test_debug_has_activity_fn():
    from ghosttraffic.obs.debug import activity, snapshot, clear
    clear()
    activity("test.event", foo="bar", n=7)
    recs = snapshot()
    assert any(r["source"] == "activity" and r["kind"] == "test.event"
               for r in recs)
    rec = next(r for r in recs if r["kind"] == "test.event")
    assert rec["detail"] == {"foo": "bar", "n": 7}


def test_debug_captures_info_when_verbose():
    """GT_DEBUG_VERBOSE=1 should let INFO records through."""
    import logging, os
    from ghosttraffic.obs.debug import install_log_handler, clear, snapshot
    os.environ["GT_DEBUG_VERBOSE"] = "1"
    install_log_handler()
    clear()
    logging.getLogger("ghosttraffic.test").info("hello info")
    recs = snapshot()
    assert any("hello info" in r["message"] for r in recs), \
        "INFO should surface when verbose on"


def test_debug_drops_info_when_verbose_off():
    import logging, os
    from ghosttraffic.obs.debug import install_log_handler, clear, snapshot
    os.environ["GT_DEBUG_VERBOSE"] = "0"
    install_log_handler()
    clear()
    logging.getLogger("ghosttraffic.test").info("silent info")
    logging.getLogger("ghosttraffic.test").warning("noisy warning")
    recs = snapshot()
    # verbose OFF → INFO dropped, WARNING still captured
    assert not any("silent info" in r["message"] for r in recs)
    assert any("noisy warning" in r["message"] for r in recs)
    # restore default
    os.environ["GT_DEBUG_VERBOSE"] = "1"


def test_debug_buffer_bumped_to_10000():
    import ghosttraffic.obs.debug as d
    assert d._CAP == 10000, "ring buffer should hold 10k entries"


def test_worker_emits_session_start_end_activity():
    src = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert '_act("session.start",' in src
    assert '_act("session.end",' in src


def test_router_emits_proxy_mint_activity():
    src = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    assert '_act("proxy.mint",' in src


def test_runner_emits_step_enter_activity():
    src = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert '_act("step.enter",' in src


def test_settings_emits_save_activity():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert '_act("settings.save",' in src


def test_cron_emits_fire_activity():
    src = pathlib.Path("src/ghosttraffic/scheduler/cron.py").read_text(encoding="utf-8")
    assert '_act("cron.fire",' in src


def test_scheduler_start_stop_emit_activity():
    src = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert '_act("scheduler.start",' in src
    assert '_act("scheduler.stop")' in src
