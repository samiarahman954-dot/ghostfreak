from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms
from ghosttraffic.journeys.entries._base import click_first_matching_link, dismiss_consent


async def enter_via_yahoo(actor: Actor, *, keyword: str,
                           target_hostname: str,
                           rng: random.Random | None = None,
                           **_: object) -> bool:
    rng = rng or random.Random()
    cc = actor.profile.geo_country.lower()
    host = {"jp": "yahoo.co.jp", "de": "de.yahoo.com", "fr": "fr.yahoo.com",
            "uk": "uk.yahoo.com", "gb": "uk.yahoo.com"}.get(cc, "www.yahoo.com")
    await actor.page.goto(f"https://{host}/", wait_until="domcontentloaded",
                           timeout=45_000)
    await dismiss_consent(actor.page)
    if not await actor.type_into('input[name="p"], input#ybar-sbq', keyword):
        return False
    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.randint(150, 600))
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.randint(1400, 3200))
    await actor.scroll(rng.uniform(200, 500))
    return await click_first_matching_link(
        actor.page, "h3.title a, a.ac-algo", target_hostname, rng,
    )
