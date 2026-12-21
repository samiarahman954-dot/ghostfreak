from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_google_discover(actor: Actor, *, target_url: str,
                                     rng: random.Random | None = None,
                                     **_: object) -> bool:
    """Google Discover feed card tap — mobile-only. Referer is the Discover
    page itself; UA must be Chrome-Mobile so the funnel matches."""
    rng = rng or random.Random()
    await goto_with_referrer(actor.page, target_url,
                              referrer="https://www.google.com/")
    await actor.page.wait_for_timeout(rng.randint(400, 1100))
    return True
