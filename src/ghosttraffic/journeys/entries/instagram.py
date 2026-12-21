from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_instagram(actor: Actor, *, target_url: str,
                               rng: random.Random | None = None,
                               **_: object) -> bool:
    """Instagram outbound: `linkinbio` style click from a profile. The in-app
    browser sets its own UA, which should already be applied via the profile's
    `in_app_hint`. We only set the referer here."""
    rng = rng or random.Random()
    await goto_with_referrer(actor.page, target_url,
                              referrer="https://www.instagram.com/")
    await actor.page.wait_for_timeout(rng.randint(400, 1100))
    return True
