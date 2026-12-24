from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_via_whatsapp(actor: Actor, *, target_url: str,
                              rng: random.Random | None = None,
                              **_: object) -> bool:
    """WhatsApp outbound: no referer header (links open in in-app webview).
    What differentiates it: UA must be WebView-style and the click is near-
    instant. Profile.in_app_hint handles the UA; we just navigate."""
    rng = rng or random.Random()
    await actor.page.goto(target_url, referer="",
                           wait_until="domcontentloaded", timeout=75_000)
    # WA users tap faster than SERP users — minimal post-nav dwell before
    # the behavior layer takes over.
    await actor.page.wait_for_timeout(rng.randint(200, 600))
    return True
