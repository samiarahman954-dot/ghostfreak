from __future__ import annotations

import pytest

from ghosttraffic.browser.resource_governor import (
    GovernorConfig, ResourceGovernor,
)


class _FakeGov(ResourceGovernor):
    """Stub virtual_memory so tests don't drift with host RAM pressure."""
    def __init__(self, available_mb: int, cfg: GovernorConfig | None = None):
        super().__init__(cfg=cfg)
        self._fake = available_mb

    def _available_mb(self) -> int:  # type: ignore[override]
        return self._fake


def test_mode_env_low(monkeypatch):
    monkeypatch.setenv("GT_RAM_MODE", "low")
    cfg = GovernorConfig.from_env()
    assert cfg.mode == "low"
    assert cfg.per_session_mb == 300


def test_mode_env_high(monkeypatch):
    monkeypatch.setenv("GT_RAM_MODE", "high")
    cfg = GovernorConfig.from_env()
    assert cfg.per_session_mb == 600
    assert cfg.safety_buffer_mb == 256


def test_env_override_wins(monkeypatch):
    monkeypatch.setenv("GT_RAM_MODE", "normal")
    monkeypatch.setenv("GT_RAM_PER_SESSION_MB", "250")
    cfg = GovernorConfig.from_env()
    assert cfg.per_session_mb == 250


def test_recommended_8gb_normal():
    cfg = GovernorConfig(per_session_mb=400, reserve_app_mb=400,
                          safety_buffer_mb=512, hard_cap=16)
    g = _FakeGov(available_mb=6000, cfg=cfg)   # ~6 GB free on an 8 GB host
    # usable = 6000 - 400 - 512 = 5088 → /400 = 12 → capped at 16
    assert g.recommended_concurrency() == 12


def test_recommended_8gb_low_mode():
    cfg = GovernorConfig(per_session_mb=300, reserve_app_mb=400,
                          safety_buffer_mb=768, hard_cap=16)
    g = _FakeGov(available_mb=4500, cfg=cfg)   # tighter scenario
    # usable = 4500 - 400 - 768 = 3332 → /300 = 11
    assert g.recommended_concurrency() == 11


def test_recommended_tight_memory_returns_at_least_one():
    cfg = GovernorConfig(per_session_mb=400, reserve_app_mb=400,
                          safety_buffer_mb=1000, hard_cap=16)
    g = _FakeGov(available_mb=900, cfg=cfg)
    assert g.recommended_concurrency() == 1


def test_can_launch_denies_when_buffer_at_risk():
    cfg = GovernorConfig(per_session_mb=400, safety_buffer_mb=512, hard_cap=16)
    g = _FakeGov(available_mb=800, cfg=cfg)
    # projected after launch = 800 - 400 = 400 < 512 buffer → deny
    assert g.can_launch(inflight=0) is False


def test_can_launch_allows_when_headroom_is_safe():
    cfg = GovernorConfig(per_session_mb=400, safety_buffer_mb=512, hard_cap=16)
    g = _FakeGov(available_mb=2000, cfg=cfg)
    assert g.can_launch(inflight=1) is True


def test_hard_cap_enforced():
    cfg = GovernorConfig(per_session_mb=200, safety_buffer_mb=256, hard_cap=4)
    g = _FakeGov(available_mb=8000, cfg=cfg)
    assert g.recommended_concurrency() == 4


def test_can_launch_denies_at_hard_cap():
    cfg = GovernorConfig(per_session_mb=200, safety_buffer_mb=256, hard_cap=2)
    g = _FakeGov(available_mb=8000, cfg=cfg)
    assert g.can_launch(inflight=2) is False
