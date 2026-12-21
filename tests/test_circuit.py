from __future__ import annotations

import time

from ghosttraffic.proxies.circuit import CircuitBreaker


def test_closed_by_default():
    cb = CircuitBreaker(window=5, error_threshold=0.5, base_cooldown=1.0)
    assert cb.allow("iproyal", "US") is True


def test_opens_after_threshold():
    cb = CircuitBreaker(window=4, error_threshold=0.5, base_cooldown=5.0)
    for _ in range(4):
        cb.record("iproyal", "US", False)
    assert cb.allow("iproyal", "US") is False


def test_cooldown_expires_then_probe_recovers():
    cb = CircuitBreaker(window=4, error_threshold=0.5,
                        base_cooldown=0.05, max_cooldown=1.0)
    for _ in range(4):
        cb.record("iproyal", "US", False)
    assert cb.allow("iproyal", "US") is False
    time.sleep(0.07)
    assert cb.allow("iproyal", "US") is True
    cb.record("iproyal", "US", True)       # probe success closes
    st = cb.status()["iproyal:US"]
    assert st["open"] is False


def test_probe_failure_doubles_cooldown():
    cb = CircuitBreaker(window=4, error_threshold=0.5,
                        base_cooldown=0.05, max_cooldown=10.0)
    for _ in range(4):
        cb.record("iproyal", "US", False)
    time.sleep(0.07)
    assert cb.allow("iproyal", "US") is True
    cb.record("iproyal", "US", False)      # probe fails → re-open, doubled
    st = cb.status()["iproyal:US"]
    assert st["open"] is True
    assert st["cooldown_s"] > 0.08
