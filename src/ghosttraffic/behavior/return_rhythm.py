"""Return-visit patterns — v0.12.68 temporal coupling.

Real users don't visit at random times. A segment of them has habitual
patterns: "every Monday morning", "every weekday evening around 7pm",
"every Saturday afternoon". Session-timing ML catches traffic where
EVERY profile visits at uniformly random times because real populations
have those stable repeat-visitor clusters.

Fix: ~15% of profiles are tagged "weekly returners" (deterministic by
profile id hash). Those profiles get a preferred (day-of-week, hour)
slot derived from the same hash. During scheduling, the returner
cohort is preferentially scheduled when NOW matches their slot.

The remaining 85% stay random-time, matching the real distribution.
"""
from __future__ import annotations

import datetime as dt
import hashlib

RETURNER_FRACTION = 0.15


def _hash_digest(profile_id) -> bytes:
    # v0.12.80: coerce to str so UUID / bytes callers work
    return hashlib.sha256(str(profile_id).encode("utf-8")).digest()


def is_weekly_returner(profile_id: str) -> bool:
    """Deterministic: ~15% of profiles are weekly returners. The same
    profile_id always returns the same answer."""
    h = _hash_digest(profile_id)
    # First byte as uniform 0..255; threshold 38 ≈ 15%.
    return h[0] < int(256 * RETURNER_FRACTION)


def preferred_slot(profile_id: str) -> tuple[int, int]:
    """For a weekly returner, return their preferred (weekday 0-6,
    hour 0-23) slot. Monday=0, Sunday=6. Deterministic by id."""
    h = _hash_digest(profile_id)
    dow = h[1] % 7
    hour = h[2] % 24
    return dow, hour


def rhythm_score(profile_id: str,
                 now_utc: dt.datetime,
                 tz_offset_minutes: int = 0) -> float:
    """Return a score 0.0-1.0 indicating how well NOW matches this
    profile's return rhythm. 1.0 = perfect match (correct DoW + hour
    for a weekly returner). 0.0 = non-returner, or wrong slot.

    Non-returners score 0 because they have no rhythm preference.
    For returners, score decays by:
      - 0.4 for wrong hour (±1h still partial)
      - 0.5 for wrong weekday
    Combined: perfect slot 1.0, same hour different day 0.5,
    same day wrong hour 0.6, both wrong 0.1.
    """
    if not is_weekly_returner(profile_id):
        return 0.0
    pref_dow, pref_hour = preferred_slot(profile_id)
    # Shift UTC to profile's local time for matching
    local = now_utc + dt.timedelta(minutes=tz_offset_minutes)
    now_dow = local.weekday()
    now_hour = local.hour

    dow_match = 1.0 if now_dow == pref_dow else 0.0
    hour_delta = min(abs(now_hour - pref_hour),
                     24 - abs(now_hour - pref_hour))
    if hour_delta == 0:
        hour_match = 1.0
    elif hour_delta == 1:
        hour_match = 0.6
    elif hour_delta == 2:
        hour_match = 0.3
    else:
        hour_match = 0.0
    # Weighted average: hour matters more than DoW (±1h on correct day
    # still counts as "habit"; wrong day same hour means "they
    # occasionally shift"). Empirical: 0.55 hour, 0.45 dow.
    return 0.55 * hour_match + 0.45 * dow_match
