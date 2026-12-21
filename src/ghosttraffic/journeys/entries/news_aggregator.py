from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


_HOSTS = ["flipboard.com", "www.smartnews.com", "news.yahoo.com",
          "www.msn.com", "news.google.com"]


async def enter_via_news_aggregator(actor: Actor, *, target_url: str,
                                     rng: random.Random | None = None,
                                     **_: object) -> bool:
    rng = rng or random.Random()
    host = rng.choice(_HOSTS)
    ref = f"https://{host}/"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(500, 1400))
    return True
