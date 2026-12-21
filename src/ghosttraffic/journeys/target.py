from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor


async def on_target(actor: Actor, *, min_seconds: int, max_seconds: int,
                    rng: random.Random | None = None,
                    hover_selector: str | None = None) -> float:
    rng = rng or random.Random()
    duration_s = rng.uniform(min_seconds, max_seconds)
    vp = actor.page.viewport_size or {"width": 360, "height": 780}
    elapsed = 0.0

    first_pause = rng.uniform(2.0, 6.0)
    await actor.page.wait_for_timeout(first_pause * 1000)
    elapsed += first_pause

    while elapsed < duration_s:
        scroll_amt = rng.uniform(vp["height"] * 0.35, vp["height"] * 0.90)
        await actor.scroll(scroll_amt)
        elapsed += 0.6

        read_s = rng.uniform(4.0, 12.0)
        read_s = min(read_s, duration_s - elapsed)
        if read_s <= 0:
            break
        await actor.page.wait_for_timeout(read_s * 1000)
        elapsed += read_s

        if rng.random() < 0.18:
            await actor.scroll(-rng.uniform(100, 400))
            await actor.page.wait_for_timeout(rng.uniform(1500, 3500))
            elapsed += 2.0

        if rng.random() < 0.25:
            try:
                if hover_selector:
                    # view-only: text-only selector, never interactive
                    await actor.hover_random_element([hover_selector])
                else:
                    await actor.hover_random_element([
                        "article a", "main a", "a[href^='/']",
                    ])
            except Exception:
                pass

    return elapsed
