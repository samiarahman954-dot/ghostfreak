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
                rng: random.Random, *, steps: int,
                overshoot: bool | None = None) -> list[tuple[float, float]]:
    """Cubic Bezier path with two offset control points.

    v0.12.58 enhancements:
      - Overshoot + correction: for fast long-distance moves, humans
        overshoot the target by 8-25px and correct back. Mimics eye-to-
        hand lag + motor control. Triggered ~25% on paths > 150px.
      - Micro-tremor: every sample gets ±(0.3-1.2)px of high-frequency
        noise. Real cursors are never perfectly smooth.
      - Non-linear ease-in-out (cubic) with a small random exponent
        shift so acceleration profile varies session-to-session.

    overshoot=None → auto-decide. True/False to force.
    """
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    dist = math.hypot(dx, dy) or 1.0

    if overshoot is None:
        overshoot = (dist > 150.0 and rng.random() < 0.25)

    perp = min(80.0, dist * rng.uniform(0.08, 0.22)) * rng.choice((-1, 1))
    nx, ny = (-dy / dist, dx / dist)

    c1 = (src[0] + dx * 0.33 + nx * perp * rng.uniform(0.6, 1.1),
          src[1] + dy * 0.33 + ny * perp * rng.uniform(0.6, 1.1))
    c2 = (src[0] + dx * 0.66 + nx * perp * rng.uniform(0.3, 0.8),
          src[1] + dy * 0.66 + ny * perp * rng.uniform(0.3, 0.8))

    # Pick a slightly past-target point if overshooting, then add a
    # short correction leg back to dst.
    if overshoot:
        ux, uy = dx / dist, dy / dist
        over_dist = rng.uniform(8.0, 25.0)
        past = (dst[0] + ux * over_dist, dst[1] + uy * over_dist)
        main_steps = max(6, int(steps * 0.8))
        corr_steps = steps - main_steps
    else:
        past = dst
        main_steps = steps
        corr_steps = 0

    # Variable acceleration exponent — sometimes faster start, sometimes
    # slower, breaks the fixed ease-in-out signature.
    # smoothstep(t) = t^k * (k+1 - k*t) / 1 for k near 2 is close to the
    # default. We vary k in [1.7, 2.3].
    k = rng.uniform(1.7, 2.3)

    out: list[tuple[float, float]] = []
    for i in range(1, main_steps + 1):
        t = i / main_steps
        # Generalized ease-in-out with varied exponent
        t_e = (t ** k) * (k + 1.0 - k * t) / (k - 1.0 + 1.0) if k != 1 else t * t * (3.0 - 2.0 * t)
        # fallback to classic smoothstep if numerical weirdness
        if not (0.0 <= t_e <= 1.5):
            t_e = t * t * (3.0 - 2.0 * t)
        pt = _bezier(src, c1, c2, past, t_e)
        # Micro-tremor: ±1px high-frequency jitter
        tremor = 0.6
        out.append((pt[0] + rng.uniform(-tremor, tremor),
                    pt[1] + rng.uniform(-tremor, tremor)))

    # Correction phase: short straight segment with tremor, past → dst
    if corr_steps > 0:
        for i in range(1, corr_steps + 1):
            t = i / corr_steps
            # Decelerate into dst
            t_e = 1.0 - (1.0 - t) ** 2
            x = past[0] + (dst[0] - past[0]) * t_e
            y = past[1] + (dst[1] - past[1]) * t_e
            out.append((x + rng.uniform(-0.4, 0.4),
                        y + rng.uniform(-0.4, 0.4)))

    # Ensure final sample is exactly the target (within sub-pixel)
    if out:
        out[-1] = (dst[0], dst[1])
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
