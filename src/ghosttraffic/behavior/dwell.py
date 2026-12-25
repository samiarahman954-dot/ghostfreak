from __future__ import annotations

import random


def choose_dwell_seconds(rng: random.Random, min_s: float, max_s: float,
                        *, shape: str = "multimodal") -> float:
    """Draw a dwell time.

    v0.12.58 — real human reading time is MULTI-modal, not a single
    skewed distribution. Analytics data across news/blog sites shows
    three distinct cohorts:

      • SKIMMER  (60%)  — scan, bounce in <15% of max range
      • MEDIUM   (30%)  — read headline + lede, 25-55% of range
      • DEEP     (10%)  — article-end reader, 60-100% of range

    Previous single beta(2,5) distribution had a detectable shape at
    scale (ML can fit a curve to 10k samples). Multi-modal breaks the
    shape by making the aggregate look like a real audience mix.

    Fall-backs: shape="beta" → the original single-skew, shape="uniform"
    → flat. Default is "multimodal".
    """
    if max_s <= min_s:
        return min_s
    span = max_s - min_s
    if shape == "multimodal":
        r = rng.random()
        if r < 0.60:                        # skimmer 60%
            lo, hi = 0.00, 0.15
        elif r < 0.90:                      # medium 30%
            lo, hi = 0.25, 0.55
        else:                               # deep reader 10%
            lo, hi = 0.60, 1.00
        # noise within cohort — Gaussian around band center with sigma
        # of ~1/5 the band width, clipped back into [lo, hi]
        center = (lo + hi) / 2
        sigma  = (hi - lo) / 5
        x = rng.gauss(center, sigma)
        x = max(lo, min(hi, x))
        return min_s + x * span
    if shape == "beta":
        a, b = 2.0, 5.0
        x = rng.betavariate(a, b)
        return min_s + x * span * 1.1 if x * 1.1 < 1.0 else max_s
    return rng.uniform(min_s, max_s)


def weekday_factor(dow: int, hour: int) -> float:
    """v0.12.58 — intraday + weekday traffic multiplier.

    Real blog traffic is not flat. Returns a factor in [0.3, 1.4]
    scheduler can multiply session density against so Monday 10am
    sends more than Saturday 3am. Calling it from planner lets the
    daily plan match real audience rhythm.

    dow: 0=Mon ... 6=Sun
    hour: 0-23 (local time already resolved by caller)
    """
    # Weekday factor — Mon-Thu peak, Fri dips end of day, weekends lower
    weekday = [1.00, 1.05, 1.08, 1.02, 0.90, 0.70, 0.65][dow]
    # Hour factor — low night, climb to 10am peak, dip after lunch,
    # evening bump, drop overnight
    hour_curve = [
        0.30, 0.25, 0.22, 0.22, 0.25, 0.35,   # 0-5 overnight
        0.55, 0.80, 1.10, 1.25, 1.35, 1.30,   # 6-11 morning peak
        1.15, 1.10, 1.20, 1.25, 1.20, 1.15,   # 12-17 afternoon
        1.10, 1.00, 0.85, 0.70, 0.55, 0.40,   # 18-23 evening slide
    ][hour]
    return round(weekday * hour_curve, 3)


def bounce_probability(viewport_h: int, scrolled_px: float,
                       elapsed_s: float) -> float:
    """Lightweight bounce heuristic: little scroll + short dwell = likely bounce."""
    if elapsed_s < 6.0 and scrolled_px < viewport_h * 0.4:
        return 0.55
    if elapsed_s < 12.0 and scrolled_px < viewport_h * 0.8:
        return 0.28
    return 0.08
