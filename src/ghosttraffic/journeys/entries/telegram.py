from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_via_telegram(actor: Actor, *, target_url: str,
                              rng: random.Random | None = None,
                              **_: object) -> bool:
    """Telegram link clicks: desktop opens in system browser (referer blank),
    mobile opens in Telegram's own webview. Same effect for the ad network:
    blank referer, correct UA."""
    rng = rng or random.Random()
    await actor.page.goto(target_url, referer="",
                           wait_until="domcontentloaded", timeout=75_000)
    await actor.page.wait_for_timeout(rng.randint(300, 800))
    return True
