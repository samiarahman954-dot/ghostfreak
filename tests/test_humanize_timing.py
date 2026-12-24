"""Regression: humanized cooldown + active-hours preference.

v0.12.33 introduces two fixes to defeat fixed timing patterns:
1. cooldown_for_profile returns power-law distribution instead of
   a flat 2-4h band.
2. is_profile_active_hour honours chronotype in the profile's own
   timezone.
"""
from __future__ import annotations

import random
from collections import Counter
from datetime import datetime, timezone
from types import SimpleNamespace

from ghosttraffic.behavior.humanize_timing import (
    cooldown_for_profile,
    is_profile_active_hour,
)


def test_cooldown_distribution_is_power_law():
    rng = random.Random(42)
    samples = [cooldown_for_profile(rng) for _ in range(5000)]
    short = sum(1 for s in samples if 1.0 <= s <= 3.0)
    medium = sum(1 for s in samples if 3.0 < s <= 12.0)
    long_ = sum(1 for s in samples if 12.0 < s <= 24.0)
    tail = sum(1 for s in samples if 24.0 < s <= 48.0)
    # Approximately 30/45/20/5 distribution ±5%.
    assert 0.25 <= short / 5000 <= 0.35
    assert 0.40 <= medium / 5000 <= 0.50
    assert 0.15 <= long_ / 5000 <= 0.25
    assert 0.02 <= tail / 5000 <= 0.08


def test_cooldown_bounds():
    rng = random.Random(1)
    for _ in range(1000):
        c = cooldown_for_profile(rng)
        assert 1.0 <= c <= 48.0


def test_active_hour_match():
    """Profile whose active_hours cover the local hour → True."""
    # Use UTC for easy reasoning.
    prof = SimpleNamespace(
        timezone="UTC",
        active_hours=list(range(0, 24)),  # always active
    )
    now = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)
    assert is_profile_active_hour(prof, now) is True


def test_active_hour_off():
    prof = SimpleNamespace(
        timezone="UTC",
        active_hours=[0, 1, 2],  # only midnight-2am UTC
    )
    now = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)
    assert is_profile_active_hour(prof, now) is False


def test_active_hour_respects_profile_tz():
    """Profile in NY timezone, active 6-18 local, UTC 15:00 = NY 10:00."""
    prof = SimpleNamespace(
        timezone="America/New_York",
        active_hours=list(range(6, 19)),  # 6am-6pm NY
    )
    # 15:00 UTC = 10:00 NY → should be active
    now = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
    assert is_profile_active_hour(prof, now) is True


def test_active_hour_unknown_tz_fails_open():
    """Unknown timezone shouldn't block queueing."""
    prof = SimpleNamespace(
        timezone="Mars/Olympus_Mons",
        active_hours=[0, 1],
    )
    now = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)
    assert is_profile_active_hour(prof, now) is True


def test_active_hour_empty_fails_open():
    """Profile without chronotype data → allow."""
    prof = SimpleNamespace(timezone="UTC", active_hours=[])
    now = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)
    assert is_profile_active_hour(prof, now) is True
