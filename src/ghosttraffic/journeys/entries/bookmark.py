from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_via_bookmark(actor: Actor, *, target_url: str,
                              rng: random.Random | None = None,
                              **_: object) -> bool:
    """Bookmark / typed-URL. v0.12.91: bookmark now spoofs a plausible
    self-referrer (home page of the target's own domain) so analytics
    classifies it as 'Internal/Direct' not raw 'Direct / Unknown'.
    This is what a REAL bookmark hit looks like — Chrome often sends
    the site's own root as referrer on repeat visits."""
    from urllib.parse import urlparse
    from ghosttraffic.journeys.entries._base import goto_with_referrer
    rng = rng or random.Random()
    # Build self-referrer: https://host/ — looks like user clicked
    # from their own cached home page
    try:
        parsed = urlparse(target_url)
        self_ref = f"{parsed.scheme}://{parsed.netloc}/"
    except Exception:
        self_ref = ""
    if self_ref:
        await goto_with_referrer(actor.page, target_url, referrer=self_ref)
    else:
        await actor.page.goto(target_url, wait_until="domcontentloaded",
                               timeout=75_000)
    await actor.page.wait_for_timeout(rng.randint(400, 1100))
    return True
