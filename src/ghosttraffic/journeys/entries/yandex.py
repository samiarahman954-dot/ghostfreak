from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms
from ghosttraffic.journeys.entries._base import (
    click_first_matching_link, dismiss_consent,
)


async def enter_via_yandex(actor: Actor, *, keyword: str,
                            target_hostname: str,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    url = "https://ya.ru/" if actor.profile.geo_country == "RU" else "https://yandex.com/"
    await actor.page.goto(url, wait_until="domcontentloaded", timeout=45_000)
    await dismiss_consent(actor.page)

    if not await actor.type_into('input[name="text"], input#text', keyword):
        return False
    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.randint(200, 700))
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.randint(1500, 3500))
    await actor.scroll(rng.uniform(200, 500))
    await actor.page.wait_for_timeout(rng.randint(800, 1800))
    return await click_first_matching_link(
        actor.page, "li.serp-item a.OrganicTitle-Link, a.Link", target_hostname, rng,
    )
