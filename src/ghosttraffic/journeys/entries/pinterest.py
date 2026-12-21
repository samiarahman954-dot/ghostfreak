from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_pinterest(actor: Actor, *, target_url: str,
                               rng: random.Random | None = None,
                               **_: object) -> bool:
    rng = rng or random.Random()
    pin_id = rng.randint(10_000_000_000, 999_999_999_999)
    ref = f"https://www.pinterest.com/pin/{pin_id}/"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(500, 1400))
    return True
