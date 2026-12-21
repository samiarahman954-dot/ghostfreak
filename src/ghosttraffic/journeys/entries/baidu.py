from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms
from ghosttraffic.journeys.entries._base import click_first_matching_link


async def enter_via_baidu(actor: Actor, *, keyword: str,
                           target_hostname: str,
                           rng: random.Random | None = None,
                           **_: object) -> bool:
    rng = rng or random.Random()
    await actor.page.goto("https://www.baidu.com/", wait_until="domcontentloaded",
                           timeout=45_000)
    if not await actor.type_into('input#kw, input[name="wd"]', keyword):
        return False
    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.randint(150, 700))
    # Baidu accepts Enter OR clicking #su
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.randint(1800, 3800))
    await actor.scroll(rng.uniform(220, 520))
    await actor.page.wait_for_timeout(rng.randint(900, 2000))
    return await click_first_matching_link(
        actor.page, "div.result h3 a, div#content_left a", target_hostname, rng,
    )
