from __future__ import annotations

import random


def scroll_chunks(total_px: float, rng: random.Random,
                  mu_per_tick: float = 320.0,
                  sigma_per_tick: float = 110.0) -> list[tuple[float, float]]:
    """A single scroll broken into wheel-style ticks of (delta_px, pause_ms).
    Direction follows sign(total_px). Returns [(delta, pause_ms), ...]."""
    if total_px == 0:
        return []
    direction = 1 if total_px > 0 else -1
    remaining = abs(total_px)
    out: list[tuple[float, float]] = []
    while remaining > 0.5:
        tick = max(40.0, rng.gauss(mu_per_tick, sigma_per_tick))
        tick = min(tick, remaining)
        pause = max(18.0, rng.gauss(55.0, 25.0))
        out.append((direction * tick, pause))
        remaining -= tick
    # occasional over-shoot + tiny correction
    if out and rng.random() < 0.18:
        over = rng.uniform(30, 90) * direction
        out.append((over, rng.uniform(80, 160)))
        out.append((-over * rng.uniform(0.5, 0.95), rng.uniform(100, 220)))
    return out


def read_pattern_scroll(viewport_h: int, rng: random.Random,
                        *, screens: float = 1.0) -> float:
    """How far to scroll before the next read-pause: fraction of a screen,
    skewed to ~70-110% of screen height (page-down feel)."""
    low = viewport_h * (0.55 + 0.1 * screens)
    high = viewport_h * (0.95 + 0.1 * screens)
    return rng.uniform(low, high)
