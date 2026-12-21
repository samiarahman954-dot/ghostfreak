from __future__ import annotations

import random
from urllib.parse import quote

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


async def enter_via_facebook(actor: Actor, *, target_url: str,
                              rng: random.Random | None = None,
                              **_: object) -> bool:
    """Facebook's l.facebook.com/l.php shim is the real referrer chain for
    outbound FB clicks. We hop through it so the ad network sees that exact
    referer header."""
    rng = rng or random.Random()
    shim = f"https://l.facebook.com/l.php?u={quote(target_url, safe='')}"
    try:
        await goto_with_referrer(actor.page, shim,
                                  referrer="https://www.facebook.com/")
        # The shim redirects; wait for the real landing to settle.
        await actor.page.wait_for_load_state("domcontentloaded", timeout=30_000)
        await actor.page.wait_for_timeout(rng.randint(600, 1500))
        return True
    except Exception:
        # Fallback: direct nav with the facebook referer set, no shim.
        await goto_with_referrer(actor.page, target_url,
                                  referrer="https://www.facebook.com/")
        return True
