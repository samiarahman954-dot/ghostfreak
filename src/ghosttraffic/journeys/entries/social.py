from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto
from ghosttraffic.behavior.timing import micro_pause_ms

SOCIAL_SEEDS = (
    "https://www.reddit.com/r/popular/",
    "https://www.pinterest.com/",
    "https://old.reddit.com/",
    "https://news.ycombinator.com/",
)


async def enter_via_social(actor: Actor, *, target_url: str,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    seed = rng.choice(SOCIAL_SEEDS)
    try:
        await safe_goto(actor.page, seed, timeout_ms=75_000)
    except Exception:
        return False

    await actor.page.wait_for_timeout(rng.uniform(2500, 5000))
    await actor.scroll(rng.uniform(300, 900))
    await actor.page.wait_for_timeout(rng.uniform(1500, 3000))
    await actor.scroll(rng.uniform(200, 600))
    await actor.page.wait_for_timeout(micro_pause_ms(rng) * 2)

    try:
        await actor.page.evaluate("(u) => { window.location.href = u; }", target_url)
        await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
        return True
    except Exception:
        return False
