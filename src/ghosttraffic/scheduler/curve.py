from __future__ import annotations

import datetime as _dt
import random

DEFAULT_SHAPE_LOCAL_HOUR = {
    0: 0.5, 1: 0.3, 2: 0.2, 3: 0.15, 4: 0.1, 5: 0.15,
    6: 0.4, 7: 0.9, 8: 1.3, 9: 1.5, 10: 1.6, 11: 1.6,
    12: 2.0, 13: 2.1, 14: 1.7, 15: 1.7, 16: 1.9, 17: 2.4,
    18: 2.8, 19: 3.0, 20: 3.2, 21: 3.0, 22: 2.2, 23: 1.2,
}


# v0.12.58 — weekday audience factor. Real blog traffic peaks Mon-Thu,
# dips Friday PM, drops hard on weekends. The planner multiplies
# hourly_weights_utc's result by this so chef's daily plan matches real
# audience rhythm (more sessions Monday 10am, fewer Saturday 3am).
WEEKDAY_FACTOR = [1.00, 1.05, 1.08, 1.02, 0.90, 0.70, 0.65]  # Mon..Sun


# v0.12.110 — per-niche hour shapes. Real audiences peak at different
# hours depending on the site's category. Running every campaign on
# the same curve = a loud "operator synthesis" tell when a detector
# aggregates across all of chef's sites. Chef sets campaign.niche to
# pick a shape; "generic" keeps the default blog curve.
NICHE_SHAPES = {
    # Generic blog / news
    "generic": DEFAULT_SHAPE_LOCAL_HOUR,
    # Gaming — strong evening + late night peak
    "gaming": {
        0: 2.5, 1: 2.2, 2: 1.8, 3: 1.2, 4: 0.6, 5: 0.3,
        6: 0.3, 7: 0.5, 8: 0.7, 9: 0.9, 10: 1.1, 11: 1.2,
        12: 1.3, 13: 1.4, 14: 1.5, 15: 1.8, 16: 2.2, 17: 2.6,
        18: 3.0, 19: 3.4, 20: 3.6, 21: 3.5, 22: 3.2, 23: 2.9,
    },
    # Finance — strong morning peak (pre-market), secondary at lunch
    "finance": {
        0: 0.2, 1: 0.1, 2: 0.1, 3: 0.1, 4: 0.2, 5: 0.5,
        6: 1.2, 7: 2.5, 8: 3.5, 9: 3.8, 10: 3.2, 11: 2.4,
        12: 2.2, 13: 2.0, 14: 2.0, 15: 1.8, 16: 1.6, 17: 1.4,
        18: 1.1, 19: 0.9, 20: 0.7, 21: 0.5, 22: 0.4, 23: 0.3,
    },
    # News — twin commute peaks (7am + 6pm)
    "news": {
        0: 0.3, 1: 0.2, 2: 0.1, 3: 0.1, 4: 0.2, 5: 0.5,
        6: 1.5, 7: 3.0, 8: 2.5, 9: 1.8, 10: 1.5, 11: 1.5,
        12: 1.7, 13: 1.6, 14: 1.4, 15: 1.4, 16: 1.6, 17: 2.6,
        18: 3.2, 19: 2.8, 20: 2.2, 21: 1.8, 22: 1.4, 23: 0.8,
    },
    # Entertainment / streaming — evening to late night
    "entertainment": {
        0: 1.8, 1: 1.4, 2: 1.0, 3: 0.6, 4: 0.3, 5: 0.2,
        6: 0.3, 7: 0.5, 8: 0.7, 9: 0.8, 10: 0.9, 11: 1.0,
        12: 1.2, 13: 1.3, 14: 1.3, 15: 1.4, 16: 1.6, 17: 2.0,
        18: 2.5, 19: 3.0, 20: 3.4, 21: 3.5, 22: 3.0, 23: 2.4,
    },
    # Shopping — lunchtime + evening
    "shopping": {
        0: 0.4, 1: 0.2, 2: 0.1, 3: 0.1, 4: 0.1, 5: 0.2,
        6: 0.4, 7: 0.8, 8: 1.2, 9: 1.5, 10: 1.7, 11: 1.9,
        12: 2.4, 13: 2.5, 14: 2.1, 15: 2.0, 16: 2.1, 17: 2.3,
        18: 2.5, 19: 2.6, 20: 2.5, 21: 2.2, 22: 1.6, 23: 0.9,
    },
    # Adult — late evening + overnight peak
    "adult": {
        0: 2.8, 1: 2.4, 2: 1.9, 3: 1.3, 4: 0.7, 5: 0.4,
        6: 0.4, 7: 0.5, 8: 0.6, 9: 0.7, 10: 0.8, 11: 0.9,
        12: 1.0, 13: 1.1, 14: 1.1, 15: 1.2, 16: 1.3, 17: 1.6,
        18: 2.0, 19: 2.4, 20: 2.9, 21: 3.3, 22: 3.4, 23: 3.2,
    },
}


_WEEKEND_GENERIC = {
    0: 0.6, 1: 0.5, 2: 0.4, 3: 0.3, 4: 0.2, 5: 0.2,
    6: 0.3, 7: 0.5, 8: 0.7, 9: 1.0, 10: 1.3, 11: 1.6,
    12: 1.8, 13: 1.9, 14: 2.0, 15: 2.1, 16: 2.2, 17: 2.4,
    18: 2.6, 19: 2.8, 20: 3.0, 21: 2.8, 22: 2.4, 23: 1.6,
}


def shape_for_date(date: _dt.date,
                    niche: str | None = None) -> dict[int, float]:
    """Return the hour-weight shape for a given date, picking the
    niche-specific curve where niche is set. "generic" (or None) keeps
    the legacy blog shape with a weekend variant.

    v0.12.58 — different weekday vs weekend SHAPE means the planner's
    output varies per day, so a detector cannot learn one fixed
    distribution from amader daily plans.
    v0.12.110 — niche-aware so each campaign's site category gets its
    own real audience rhythm (gaming peaks late evening, finance peaks
    at market open, news on commute, etc.). On weekends, niche curves
    still apply (gamers play more on weekends, markets close so finance
    flat-lines, news stays bi-modal).
    """
    nk = (niche or "generic").lower().strip()
    if nk not in NICHE_SHAPES:
        nk = "generic"
    dow = date.weekday()  # 0=Mon .. 6=Sun
    if nk == "generic" and dow >= 5:
        return _WEEKEND_GENERIC
    if nk == "finance" and dow >= 5:
        # Markets closed — finance traffic drops hard and flattens
        return {h: 0.5 for h in range(24)}
    return NICHE_SHAPES[nk]


def hourly_weights_utc(total_sessions: int, tz_offset_hours: int,
                        shape: dict[int, float] | None = None) -> dict[int, int]:
    shape = shape or DEFAULT_SHAPE_LOCAL_HOUR
    total_weight = sum(shape.values())
    per_hour: dict[int, int] = {h: 0 for h in range(24)}

    for local_h, w in shape.items():
        n = int(round(total_sessions * (w / total_weight)))
        utc_h = (local_h - tz_offset_hours) % 24
        per_hour[utc_h] += n

    diff = total_sessions - sum(per_hour.values())
    if diff != 0:
        hours = sorted(per_hour.keys(), key=lambda h: -per_hour[h])
        for h in hours:
            if diff == 0:
                break
            per_hour[h] += (1 if diff > 0 else -1)
            diff += -1 if diff > 0 else 1
    return per_hour


def suggested_target_for_day(base_daily: int,
                              date: _dt.date | None = None) -> int:
    """v0.12.110 — scale a baseline daily count by WEEKDAY_FACTOR for
    a given date. Used by adaptive-scaler / cron auto-planner to pick
    the right day-of-week target; NOT applied inside plan_day itself
    because that would silently shrink chef's explicit target.
    """
    d = date or _dt.date.today()
    return max(0, int(round(base_daily * WEEKDAY_FACTOR[d.weekday()])))


def jitter_within_hour(count: int, hour: int,
                        rng: random.Random | None = None) -> list[int]:
    rng = rng or random.Random()
    if count <= 0:
        return []
    gaps = [rng.expovariate(1.0) for _ in range(count)]
    total = sum(gaps) or 1.0
    scale = 60.0 / total
    cur = 0.0
    out: list[int] = []
    for g in gaps:
        cur += g * scale
        out.append(min(59, int(cur)))
    return out
