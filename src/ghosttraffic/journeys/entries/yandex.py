from __future__ import annotations

import logging
import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import (
    safe_goto, dismiss_consent_loop, click_rank_or_match,
)
from ghosttraffic.behavior.timing import micro_pause_ms

log = logging.getLogger(__name__)


async def enter_via_yandex(actor: Actor, *, keyword: str,
                            target_hostname: str,
                            find_by_hostname: bool = True,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    ok = await safe_goto(actor.page, "https://yandex.com/",
                          timeout_ms=75_000)
    if not ok:
        log.info("yandex: safe_goto failed")
        return False

    await dismiss_consent_loop(actor.page, rng)

    typed = await actor.type_into(
        'input[name="text"], input#text',
        keyword, timeout_ms=10_000,
    )
    if not typed:
        await dismiss_consent_loop(actor.page, rng)
        typed = await actor.type_into(
            'input[name="text"], input#text',
            keyword, timeout_ms=8_000,
        )
    if not typed:
        log.info("yandex: search box not found")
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
        actor.page, 'li.serp-item a.OrganicTitle-Link, h2 a',
        target_hostname, rng,
        skip_hosts=("yandex.", "ya.ru"),
    )
