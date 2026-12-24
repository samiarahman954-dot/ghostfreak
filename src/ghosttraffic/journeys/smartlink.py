from __future__ import annotations

import random
from urllib.parse import urlparse

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.behavior.timing import micro_pause_ms


async def click_smartlink(actor: Actor, *, selector: str | None,
                           url: str | None,
                           rng: random.Random | None = None) -> bool:
    rng = rng or random.Random()

    if selector:
        try:
            el = await actor.page.query_selector(selector)
            if not el:
                return False
            await el.scroll_into_view_if_needed(timeout=5_000)
            await actor.page.wait_for_timeout(rng.uniform(700, 1800))
            # Sponsor/smartlink buttons on monetized sites are a prime
            # popad trigger — the first click fires the popunder, only
            # the second click actually navigates. click_through_popad
            # catches the popup (counts as impression) and retries.
            from ghosttraffic.behavior.popad_nav import click_through_popad
            ok = await click_through_popad(actor, el,
                                             href_fallback=url, rng=rng)
            if not ok:
                return False
        except Exception:
            return False
    elif url:
        try:
            parsed = urlparse(url)
            links = await actor.page.query_selector_all("a[href]")
            matched = False
            for link in links:
                href = await link.get_attribute("href")
                if not href:
                    continue
                if parsed.hostname and parsed.hostname in href:
                    await link.scroll_into_view_if_needed(timeout=5_000)
                    box = await link.bounding_box()
                    if not box:
                        continue
                    await actor.move_to(box["x"] + box["width"] / 2,
                                         box["y"] + box["height"] / 2,
                                         target_w=box["width"])
                    await actor.page.wait_for_timeout(micro_pause_ms(rng))
                    await link.click()
                    matched = True
                    break
            if not matched:
                return False
        except Exception:
            return False
    else:
        return False

    await actor.page.wait_for_timeout(rng.uniform(2500, 5000))
    try:
        await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    except Exception:
        pass
    return True


async def dwell_on_offer(actor: Actor, *,
                          min_seconds: int = 20,
                          max_seconds: int = 60,
                          rng: random.Random | None = None) -> float:
    rng = rng or random.Random()
    ctx = actor.page.context
    pages = ctx.pages
    if len(pages) > 1:
        offer_page = pages[-1]
    else:
        offer_page = actor.page

    duration = rng.uniform(min_seconds, max_seconds)
    elapsed = 0.0
    while elapsed < duration:
        chunk = min(duration - elapsed, rng.uniform(3.0, 8.0))
        try:
            await offer_page.mouse.wheel(0, rng.uniform(150, 400))
        except Exception:
            pass
        await offer_page.wait_for_timeout(chunk * 1000)
        elapsed += chunk
    return elapsed
