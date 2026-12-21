from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms
from ghosttraffic.journeys.entries._base import click_first_matching_link


async def enter_via_naver(actor: Actor, *, keyword: str,
                           target_hostname: str,
                           rng: random.Random | None = None,
                           **_: object) -> bool:
    rng = rng or random.Random()
    await actor.page.goto("https://www.naver.com/", wait_until="domcontentloaded",
                           timeout=45_000)
    if not await actor.type_into('input#query', keyword):
        return False
    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.randint(200, 700))
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.randint(1600, 3600))
    await actor.scroll(rng.uniform(200, 500))
    await actor.page.wait_for_timeout(rng.randint(800, 1900))
    return await click_first_matching_link(
        actor.page, "ul.lst_total a.link_tit, a.api_txt_lines", target_hostname, rng,
    )
