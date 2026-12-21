from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_twitter(actor: Actor, *, target_url: str,
                             rng: random.Random | None = None,
                             **_: object) -> bool:
    """Twitter/X: outbound clicks pass through t.co. Setting the referrer
    to t.co matches that behaviour; the ad network sees `t.co` as origin."""
    rng = rng or random.Random()
    await goto_with_referrer(actor.page, target_url,
                              referrer="https://t.co/")
    await actor.page.wait_for_timeout(rng.randint(300, 900))
    return True
