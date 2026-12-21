from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_discord(actor: Actor, *, target_url: str,
                             rng: random.Random | None = None,
                             **_: object) -> bool:
    rng = rng or random.Random()
    await goto_with_referrer(actor.page, target_url,
                              referrer="https://discord.com/")
    await actor.page.wait_for_timeout(rng.randint(300, 900))
    return True
