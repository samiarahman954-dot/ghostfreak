from __future__ import annotations

from ghosttraffic.behavior.actor import Actor
from ghosttraffic.journeys.entries._base import safe_goto


async def enter_direct(actor: Actor, *, url: str) -> bool:
    try:
        await safe_goto(actor.page, url, timeout_ms=75_000)
        return True
    except Exception:
        return False
