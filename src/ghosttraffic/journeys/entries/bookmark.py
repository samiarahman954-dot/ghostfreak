from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_via_bookmark(actor: Actor, *, target_url: str,
                              rng: random.Random | None = None,
                              **_: object) -> bool:
    """Bookmark / typed-URL. Zero referer. Only emit this for repeat-visitor
    profiles so the fraud model sees it as 'returning user'."""
    rng = rng or random.Random()
    await actor.page.goto(target_url, referer="",
                           wait_until="domcontentloaded", timeout=75_000)
    await actor.page.wait_for_timeout(rng.randint(400, 1100))
    return True
