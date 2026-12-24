"""Humanized timing helpers — defeat fixed-pattern detection.

Two functions:
  - cooldown_for_profile: power-law session-return interval instead
    of a flat 2-4h band. Most returns within 2-12h, a long tail out
    to 48h so some profiles "take a day off".
  - is_profile_active_hour: soft check against profile's chronotype
    active hours (in profile's own timezone).
"""
from __future__ import annotations

import random
from datetime import datetime
from typing import Any

try:
    import zoneinfo as _zi
except ImportError:
    from backports import zoneinfo as _zi  # type: ignore


def cooldown_for_profile(rng: random.Random | None = None) -> float:
    """Return cooldown hours before this profile can run again.

    Distribution (log-normal-ish):
      ~30% 1-3h   (same session, returned shortly)
      ~45% 3-12h  (later in the day)
      ~20% 12-24h (next day)
      ~5%  24-48h (took a day off)
    """
    r = rng or random.Random()
    pick = r.random()
    if pick < 0.30:
        return r.uniform(1.0, 3.0)
    if pick < 0.75:
        return r.uniform(3.0, 12.0)
    if pick < 0.95:
        return r.uniform(12.0, 24.0)
    return r.uniform(24.0, 48.0)


def is_profile_active_hour(profile: Any,
                            now: datetime | None = None) -> bool:
    """True if the current hour in the profile's timezone falls in
    the profile's active_hours. Used as a *soft* preference: when an
    active profile is available we prefer it, but we fall through to
    any eligible profile so the queue never starves."""
    now = now or datetime.now(_zi.ZoneInfo("UTC"))
    try:
        tz = _zi.ZoneInfo(profile.timezone)
    except Exception:
        return True  # unknown tz → don't block
    try:
        local_hour = now.astimezone(tz).hour
    except Exception:
        return True
    hours = getattr(profile, "active_hours", None) or []
    if not hours:
        return True  # no chronotype data → allow
    return local_hour in hours
