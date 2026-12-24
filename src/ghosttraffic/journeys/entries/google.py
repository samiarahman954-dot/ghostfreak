from __future__ import annotations

import random
from urllib.parse import urlparse

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto
from ghosttraffic.behavior.timing import micro_pause_ms


async def enter_via_google(actor: Actor, *, keyword: str,
                            target_hostname: str,
                            find_by_hostname: bool = True,
                            rng: random.Random | None = None,
                            **_: object) -> bool:
    rng = rng or random.Random()
    tld_by_country = {"US": "com", "GB": "co.uk", "CA": "ca",
                      "AU": "com.au", "DE": "de"}
    tld = tld_by_country.get(actor.profile.geo_country, "com")
    url = f"https://www.google.{tld}/?hl={actor.profile.languages[0]}"
    await safe_goto(actor.page, url, timeout_ms=75_000)

    consent_sel = ('button:has-text("Accept all"),'
                   'button:has-text("Alle akzeptieren"),'
                   'button:has-text("I agree"),'
                   'button:has-text("Reject all")')
    try:
        btn = await actor.page.query_selector(consent_sel)
        if btn:
            await actor.page.wait_for_timeout(micro_pause_ms(rng))
            await btn.click()
            await actor.page.wait_for_load_state("domcontentloaded")
    except Exception:
        pass

    typed = await actor.type_into('textarea[name="q"], input[name="q"]', keyword)
    if not typed:
        return False

    await actor.page.wait_for_timeout(micro_pause_ms(rng) + rng.uniform(200, 800))
    await actor.page.keyboard.press("Enter")
    await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    await actor.page.wait_for_timeout(rng.uniform(1500, 3500))

    await actor.scroll(rng.uniform(150, 450))
    await actor.page.wait_for_timeout(rng.uniform(800, 2200))

    if find_by_hostname:
        links = await actor.page.query_selector_all('div#search a')
        for link in links:
            href = await link.get_attribute("href")
            if not href or not href.startswith("http"):
                continue
            try:
                host = urlparse(href).hostname or ""
            except Exception:
                continue
            if target_hostname in host:
                await actor.page.wait_for_timeout(micro_pause_ms(rng))
                box = await link.bounding_box()
                if not box:
                    continue
                await actor.move_to(box["x"] + box["width"] / 2,
                                     box["y"] + box["height"] / 2,
                                     target_w=box["width"])
                await actor.page.wait_for_timeout(micro_pause_ms(rng))
                try:
                    await link.click()
                    await actor.page.wait_for_load_state(
                        "domcontentloaded", timeout=30_000
                    )
                    return True
                except Exception:
                    continue
        return False
    return False
