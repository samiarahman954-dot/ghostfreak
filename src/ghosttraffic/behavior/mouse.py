from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass
class CursorState:
    x: float = 0.0
    y: float = 0.0


def _bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        u * u * u * p0[0] + 3 * u * u * t * p1[0]
        + 3 * u * t * t * p2[0] + t * t * t * p3[0],
        u * u * u * p0[1] + 3 * u * u * t * p1[1]
        + 3 * u * t * t * p2[1] + t * t * t * p3[1],
    )


def bezier_path(src: tuple[float, float], dst: tuple[float, float],
                rng: random.Random, *, steps: int) -> list[tuple[float, float]]:
    """Cubic Bezier path with two offset control points. One curve, no overshoot."""
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    dist = math.hypot(dx, dy) or 1.0
    # perpendicular jitter magnitude: more for long paths, less for taps
    perp = min(80.0, dist * rng.uniform(0.08, 0.22)) * rng.choice((-1, 1))
    nx, ny = (-dy / dist, dx / dist)

    c1 = (src[0] + dx * 0.33 + nx * perp * rng.uniform(0.6, 1.1),
          src[1] + dy * 0.33 + ny * perp * rng.uniform(0.6, 1.1))
    c2 = (src[0] + dx * 0.66 + nx * perp * rng.uniform(0.3, 0.8),
          src[1] + dy * 0.66 + ny * perp * rng.uniform(0.3, 0.8))

    out: list[tuple[float, float]] = []
    for i in range(1, steps + 1):
        t = i / steps
        # ease-in-out so motion starts slow, accelerates, decelerates
        t_e = t * t * (3.0 - 2.0 * t)
        out.append(_bezier(src, c1, c2, dst, t_e))
    return out


def steps_for_distance(dist_px: float, speed_px_sec: float,
                       *, step_ms: float = 16.0) -> int:
    duration_ms = (dist_px / max(60.0, speed_px_sec)) * 1000.0
    return max(6, int(duration_ms / step_ms))


def jitter_target(x: float, y: float, w: float,
                  sigma: float, rng: random.Random) -> tuple[float, float]:
    """Pick a point near the target centre, inside the element bounds."""
    half = max(4.0, w / 2.0 - 2.0)
    jx = max(-half, min(half, rng.gauss(0, sigma)))
    jy = max(-half, min(half, rng.gauss(0, sigma)))
    return x + jx, y + jy
