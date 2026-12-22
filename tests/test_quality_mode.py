"""Tests for mode-aware quality profile."""
from __future__ import annotations

import pytest

from ghosttraffic.behavior.quality_mode import (
    is_test_mode, quality, describe_mode,
)


def test_test_mode_env_detection(monkeypatch):
    monkeypatch.setenv("GT_DIRECT_MODE", "1")
    assert is_test_mode() is True
    monkeypatch.setenv("GT_DIRECT_MODE", "true")
    assert is_test_mode() is True
    monkeypatch.setenv("GT_DIRECT_MODE", "0")
    assert is_test_mode() is False
    monkeypatch.delenv("GT_DIRECT_MODE", raising=False)
    assert is_test_mode() is False


def test_test_mode_profile_fast(monkeypatch):
    monkeypatch.setenv("GT_DIRECT_MODE", "1")
    # Clear per-field overrides so we see the raw mode defaults
    for k in ("GT_WARMUP_DWELL_MIN", "GT_WARMUP_DWELL_MAX",
              "GT_TARGET_DWELL_MIN", "GT_TARGET_DWELL_MAX"):
        monkeypatch.delenv(k, raising=False)
    q = quality()
    assert q.warmup_dwell_max <= 20  # test mode is fast
    assert q.target_dwell_max <= 90
    assert q.multi_tab_enabled is False
    assert q.cookie_warmup_enabled is False


def test_prod_mode_profile_slow_realistic(monkeypatch):
    monkeypatch.delenv("GT_DIRECT_MODE", raising=False)
    for k in ("GT_WARMUP_DWELL_MIN", "GT_WARMUP_DWELL_MAX",
              "GT_TARGET_DWELL_MIN", "GT_TARGET_DWELL_MAX",
              "GT_MULTI_TAB", "GT_COOKIE_WARMUP"):
        monkeypatch.delenv(k, raising=False)
    q = quality()
    assert q.warmup_dwell_min >= 30  # prod is realistic
    assert q.target_dwell_min >= 60
    assert q.multi_tab_enabled is True
    assert q.cookie_warmup_enabled is True


def test_env_override_wins_over_mode(monkeypatch):
    monkeypatch.setenv("GT_DIRECT_MODE", "1")
    monkeypatch.setenv("GT_TARGET_DWELL_MIN", "500")
    q = quality()
    assert q.target_dwell_min == 500  # override, not test default


def test_env_override_malformed_falls_back(monkeypatch):
    monkeypatch.setenv("GT_DIRECT_MODE", "1")
    monkeypatch.setenv("GT_TARGET_DWELL_MIN", "not-a-number")
    q = quality()
    # Falls back to test mode default, not crash
    assert q.target_dwell_min <= 60


def test_describe_mode_shape(monkeypatch):
    monkeypatch.setenv("GT_DIRECT_MODE", "1")
    d = describe_mode()
    assert "mode" in d
    assert "test" in d["mode"]
    assert d["warmup_sites_per_session"][0] <= \
           d["warmup_sites_per_session"][1]
    assert d["target_dwell_s"][0] <= d["target_dwell_s"][1]


def test_describe_mode_prod(monkeypatch):
    monkeypatch.delenv("GT_DIRECT_MODE", raising=False)
    d = describe_mode()
    assert "production" in d["mode"]
    assert d["multi_tab_enabled"] is True
