from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


_AUTHORS = ["@techtalk", "@consumerdeals", "@niche-weekly",
            "@frugaltips", "@productreviewed"]


async def enter_via_medium(actor: Actor, *, target_url: str,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    slug = rng.choice(_AUTHORS)
    ref = f"https://medium.com/{slug}/an-article-about-the-topic"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(500, 1300))
    return True
