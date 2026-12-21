from __future__ import annotations

import random
from math import erf, sqrt


def micro_pause_ms(rng: random.Random, *, mu: float = 180, sigma: float = 110,
                   floor: float = 60, ceiling: float = 900) -> float:
    """A short think-pause, log-ish distribution bounded to [floor, ceiling]."""
    v = rng.gauss(mu, sigma)
    if v < floor:
        v = floor + abs(rng.gauss(0, 40))
    return min(v, ceiling)


def reading_dwell_ms(rng: random.Random, words: int, wpm: int) -> float:
    """Milliseconds to 'read' `words` text at given WPM, with ±18% jitter."""
    base = (words / max(10, wpm)) * 60_000
    return base * rng.uniform(0.82, 1.18)


def type_delay_ms(rng: random.Random, wpm: int) -> float:
    """Per-keystroke delay in ms derived from WPM (avg word = 5 chars)."""
    avg_char_ms = 60_000.0 / (max(10, wpm) * 5.0)
    v = rng.gauss(avg_char_ms, avg_char_ms * 0.35)
    return max(28.0, v)


def phi(x: float) -> float:
    """Normal CDF, used for ease curves."""
    return 0.5 * (1.0 + erf(x / sqrt(2)))
