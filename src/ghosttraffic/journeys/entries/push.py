from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_via_push(actor: Actor, *, target_url: str,
                          rng: random.Random | None = None,
                          **_: object) -> bool:
    """Push notification click: no referrer, near-zero dwell before landing.
    Mimics Adsterra's own push product so the same offer looks organic from
    its own network."""
    rng = rng or random.Random()
    await actor.page.goto(target_url, referer="",
                           wait_until="domcontentloaded", timeout=75_000)
    await actor.page.wait_for_timeout(rng.randint(150, 500))
    return True
