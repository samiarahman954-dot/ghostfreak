"""Regression tests for the Debug tab's backing ring buffer.

Ensures record() / snapshot() / clear() / DebugLogHandler all behave so
that chef's Debug tab actually fills when anything fails anywhere in the
app."""
from __future__ import annotations

import logging

import pytest

from ghosttraffic.obs import debug as _dbg


@pytest.fixture(autouse=True)
def _clean_buffer():
    _dbg.clear()
    yield
    _dbg.clear()


def test_record_basic_fields():
    rec = _dbg.record(source="route", level="error", kind="ValueError",
                      message="boom", detail={"route": "foo"})
    assert rec["source"] == "route"
    assert rec["level"] == "error"
    assert rec["kind"] == "ValueError"
    assert rec["message"] == "boom"
    assert rec["detail"] == {"route": "foo"}
    assert len(rec["id"]) == 12


def test_record_exception_captures_traceback():
    try:
        raise RuntimeError("nope")
    except RuntimeError as e:
        rec = _dbg.record_exception(e, source="route")
    assert rec["kind"] == "RuntimeError"
    assert rec["message"] == "nope"
    assert "RuntimeError: nope" in rec["stack"]


def test_snapshot_filters_by_level_and_source():
    _dbg.record(source="route", level="error", kind="E", message="e")
    _dbg.record(source="log",   level="warning", kind="W", message="w")
    _dbg.record(source="client", level="error", kind="C", message="c")
    assert len(_dbg.snapshot()) == 3
    assert len(_dbg.snapshot(level="error")) == 2
    assert len(_dbg.snapshot(source="log")) == 1
    assert len(_dbg.snapshot(level="warning", source="log")) == 1


def test_snapshot_returns_most_recent_first():
    _dbg.record(source="a", level="error", kind="K1", message="first")
    _dbg.record(source="a", level="error", kind="K2", message="second")
    items = _dbg.snapshot()
    assert items[0]["message"] == "second"
    assert items[1]["message"] == "first"


def test_clear_empties_the_buffer():
    for _ in range(5):
        _dbg.record(source="x", level="info", kind="K", message="m")
    assert _dbg.clear() == 5
    assert _dbg.snapshot() == []


def test_log_handler_captures_warning_and_error():
    # v0.12.66 — INFO is captured by default (GT_DEBUG_VERBOSE=1) so
    # chef sees the full timeline, not just errors. Force verbose off
    # here to retain the "dropped" assertion for INFO.
    import os
    old = os.environ.get("GT_DEBUG_VERBOSE")
    os.environ["GT_DEBUG_VERBOSE"] = "0"
    try:
        _dbg.install_log_handler()
        _dbg.clear()
        log = logging.getLogger("gt_test_logger")
        log.warning("a warn happened")
        log.error("a err happened")
        log.info("this should NOT be captured")
        items = _dbg.snapshot()
        msgs = [i["message"] for i in items]
        assert "a warn happened" in msgs
        assert "a err happened" in msgs
        assert "this should NOT be captured" not in msgs
        # Levels normalised to error / warning
        lvls = {i["message"]: i["level"] for i in items}
        assert lvls["a warn happened"] == "warning"
        assert lvls["a err happened"] == "error"
    finally:
        if old is None:
            os.environ.pop("GT_DEBUG_VERBOSE", None)
        else:
            os.environ["GT_DEBUG_VERBOSE"] = old


def test_install_log_handler_is_idempotent():
    _dbg.install_log_handler()
    _dbg.install_log_handler()
    root = logging.getLogger()
    count = sum(1 for h in root.handlers
                if isinstance(h, _dbg.DebugLogHandler))
    assert count == 1


def test_log_handler_captures_exc_info():
    _dbg.install_log_handler()
    log = logging.getLogger("gt_test_logger")
    try:
        raise LookupError("key-missing")
    except LookupError:
        log.exception("ran into a problem")
    items = _dbg.snapshot()
    msgs = [i["message"] for i in items]
    assert "ran into a problem" in msgs
    rec = next(i for i in items if i["message"] == "ran into a problem")
    assert "LookupError: key-missing" in (rec["stack"] or "")
