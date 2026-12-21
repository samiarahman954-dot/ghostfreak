from __future__ import annotations

import random
import string

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import goto_with_referrer


def _slug(rng: random.Random, n: int = 7) -> str:
    return "".join(rng.choices(string.ascii_letters + string.digits, k=n))


async def enter_via_short_url(actor: Actor, *, target_url: str,
                               rng: random.Random | None = None,
                               **_: object) -> bool:
    """Simulate a bit.ly / tinyurl / cutt.ly redirector hop. We don't actually
    use a shortener; we just set the referer to one so the ad network sees the
    hop, which is normal for affiliate/offer flows."""
    rng = rng or random.Random()
    host = rng.choice(["bit.ly", "tinyurl.com", "cutt.ly", "rebrand.ly", "goo.su"])
    ref = f"https://{host}/{_slug(rng)}"
    await goto_with_referrer(actor.page, target_url, referrer=ref)
    await actor.page.wait_for_timeout(rng.randint(250, 700))
    return True
