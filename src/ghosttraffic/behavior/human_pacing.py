"""Human-pacing helpers — v0.12.95.

PerimeterX, DataDome, Akamai BMP measure time-to-first-interaction
after page load. Bots click/scroll immediately. Humans:
  1. Wait 0.5-2s after load for eyes to focus
  2. Move mouse to roughly-central area
  3. Read 1-3s before first action
  4. Then click/scroll

This module adds the 4-phase natural arrival pause before any first-
action on a newly loaded page. Call `human_arrival(actor)` right
after a navigation completes.

Also exports `micro_decoy_action` — small unimportant action (half-
scroll, mouse wiggle) that establishes "I'm reading" without
committing to anything.
"""
from __future__ import annotations

import random
from typing import Any


async def human_arrival(actor: Any, rng: random.Random | None = None,
                         min_total_ms: int = 1500,
                         max_total_ms: int = 4000) -> None:
    """4-phase arrival pause. Call once per page load, before clicks
    or scrolls. Spends the budget realistically:
      - Phase 1: freeze (eye-focus) 300-800ms
      - Phase 2: cursor wander to a soft target (viewport center ± 25%)
      - Phase 3: brief read pause 500-1500ms
      - Phase 4: tiny scroll nudge (10-40px) — "orienting"
    """
    rng = rng or random.Random()
    total = rng.randint(min_total_ms, max_total_ms)
    p1 = int(total * rng.uniform(0.15, 0.30))
    p3 = int(total * rng.uniform(0.35, 0.55))
    # Phase 2 absorbs movement time; Phase 4 is the trailing nudge
    try:
        await actor.page.wait_for_timeout(p1)
    except Exception:
        return

    # Phase 2: soft cursor move into viewport
    try:
        vp = actor.page.viewport_size
        if vp:
            tx = vp["width"] * rng.uniform(0.25, 0.75)
            ty = vp["height"] * rng.uniform(0.25, 0.60)
            if hasattr(actor, "move_to"):
                await actor.move_to(tx, ty, target_w=120)
            else:
                try:
                    await actor.page.mouse.move(tx, ty, steps=18)
                except Exception:
                    pass
    except Exception:
        pass

    # Phase 3: read
    try:
        await actor.page.wait_for_timeout(p3)
    except Exception:
        return

    # Phase 4: tiny orienting scroll
    try:
        delta = rng.randint(10, 40) * (1 if rng.random() < 0.9 else -1)
        await actor.page.evaluate(
            "(d) => window.scrollBy({top:d, behavior:'smooth'})", delta
        )
    except Exception:
        pass


async def micro_decoy_action(actor: Any, rng: random.Random | None = None) -> None:
    """Non-committal action — scroll a few pixels, mouse wiggle. Breaks
    the 'no-movement-until-click' pattern that fast bots exhibit."""
    rng = rng or random.Random()
    try:
        vp = actor.page.viewport_size
        if vp and hasattr(actor, "move_to"):
            # Wiggle: short move with random bend
            cx = vp["width"] * rng.uniform(0.3, 0.7)
            cy = vp["height"] * rng.uniform(0.3, 0.7)
            await actor.move_to(cx, cy, target_w=60)
    except Exception:
        pass
    try:
        await actor.page.wait_for_timeout(rng.randint(120, 400))
    except Exception:
        pass
    try:
        await actor.page.evaluate(
            "() => window.scrollBy({top:%d})" % rng.randint(-10, 15)
        )
    except Exception:
        pass
