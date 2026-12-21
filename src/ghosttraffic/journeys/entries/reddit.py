from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


_SUBS = ["technology", "gadgets", "frugal", "deals", "buildapc",
         "marketingresearch", "AskReddit", "LifeProTips"]


async def enter_via_reddit(actor: Actor, *, target_url: str,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    sub = rng.choice(_SUBS)
    ref = f"https://www.reddit.com/r/{sub}/"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(400, 1200))
    return True
