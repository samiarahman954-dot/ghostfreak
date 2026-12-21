from __future__ import annotations

import random

from ghosttraffic.scheduler.curve import hourly_weights_utc, jitter_within_hour


def test_hourly_weights_sum_to_target():
    for total in (0, 1, 7, 200, 2000):
        h = hourly_weights_utc(total, tz_offset_hours=-5)
        assert sum(h.values()) == total
        assert all(v >= 0 for v in h.values())


def test_hourly_weights_follow_timezone():
    west = hourly_weights_utc(240, tz_offset_hours=-8)   # PST
    east = hourly_weights_utc(240, tz_offset_hours=0)     # UTC
    # peak hour differs
    assert max(west, key=west.get) != max(east, key=east.get)


def test_jitter_within_hour_bounds():
    rng = random.Random(0)
    minutes = jitter_within_hour(50, 14, rng)
    assert len(minutes) == 50
    assert all(0 <= m <= 59 for m in minutes)
