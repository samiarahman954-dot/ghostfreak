from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms
from ghosttraffic.journeys.entries._base import click_first_matching_link, safe_goto


async def enter_via_duckduckgo(actor: Actor, *, keyword: str,
                                target_hostname: str,
                                rng: random.Random | None = None,
                                **_: object) -> bool:
    rng = rng or random.Random()
    await actor.page.goto("https://duckduckgo.com/",
                           wait_until="domcontentloaded", timeout=75_000)
    if not await actor.type_into('input#search_form_input_homepage, input[name="q"]',
                                  keyword):
        return False
    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.randint(200, 700))
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.randint(1200, 3000))
    await actor.scroll(rng.uniform(180, 450))
    return await click_first_matching_link(
        actor.page, "a.result__a, h2 a", target_hostname, rng,
    )
