from __future__ import annotations

from ghosttraffic.behavior.actor import Actor


async def enter_direct(actor: Actor, *, url: str) -> bool:
    try:
        await actor.page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        return True
    except Exception:
        return False
