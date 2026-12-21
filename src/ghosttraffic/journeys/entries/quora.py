from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_quora(actor: Actor, *, target_url: str,
                           rng: random.Random | None = None,
                           **_: object) -> bool:
    rng = rng or random.Random()
    # Quora q-slug referer — ad network sees it as research click.
    ref = "https://www.quora.com/What-is-the-best-choice"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(600, 1500))
    return True
