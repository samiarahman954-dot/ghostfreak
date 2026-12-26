from __future__ import annotations

import logging
import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import (
    safe_goto, click_rank_or_match,
)
from ghosttraffic.behavior.timing import micro_pause_ms

log = logging.getLogger(__name__)


async def enter_via_baidu(actor: Actor, *, keyword: str,
                           target_hostname: str,
                           find_by_hostname: bool = True,
                           rng: random.Random | None = None,
                           **_: object) -> bool:
    rng = rng or random.Random()
    ok = await safe_goto(actor.page, "https://www.baidu.com/",
                          timeout_ms=75_000)
    if not ok:
        log.info("baidu: safe_goto failed")
        return False

    typed = await actor.type_into(
        'input#kw, input[name="wd"]',
        keyword, timeout_ms=10_000,
    )
    if not typed:
        log.info("baidu: search box not found")
        return False

    await actor.page.wait_for_timeout(micro_pause_ms(rng))
    await actor.page.keyboard.press("Enter")
    try:
        await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    except Exception:
        pass
    await actor.page.wait_for_timeout(rng.uniform(1200, 3000))
    await actor.scroll(rng.uniform(100, 400))
    await actor.page.wait_for_timeout(rng.uniform(800, 2000))

    return await click_rank_or_match(
        actor.page, 'div.result h3 a, div.c-container h3 a',
        target_hostname, rng,
        skip_hosts=("baidu.com",),
    )
