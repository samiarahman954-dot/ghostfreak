from __future__ import annotations

import random


def choose_dwell_seconds(rng: random.Random, min_s: float, max_s: float,
                        *, shape: str = "beta") -> float:
    """Draw a dwell time; beta(2,5) skews toward the lower end (more realistic
    than uniform — most readers leave early, long tail of deep-readers)."""
    if max_s <= min_s:
        return min_s
    if shape == "beta":
        a, b = 2.0, 5.0
        x = rng.betavariate(a, b)
        # beta mean = 2/7 ~= 0.28; stretch range slightly so tail reaches max
        return min_s + x * (max_s - min_s) * 1.1 if x * 1.1 < 1.0 else max_s
    return rng.uniform(min_s, max_s)


def bounce_probability(viewport_h: int, scrolled_px: float,
                       elapsed_s: float) -> float:
    """Lightweight bounce heuristic: little scroll + short dwell = likely bounce."""
    if elapsed_s < 6.0 and scrolled_px < viewport_h * 0.4:
        return 0.55
    if elapsed_s < 12.0 and scrolled_px < viewport_h * 0.8:
        return 0.28
    return 0.08
