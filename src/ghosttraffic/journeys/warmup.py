from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor


DECOY_SITES = (
    "https://www.wikipedia.org/",
    "https://www.bbc.com/",
    "https://www.reddit.com/",
    "https://www.theguardian.com/",
    "https://www.espn.com/",
    "https://www.imdb.com/",
    "https://www.quora.com/",
    "https://www.pinterest.com/",
    "https://en.wikipedia.org/wiki/Special:Random",
)


async def browse_decoys(actor: Actor, *, n: int,
                        rng: random.Random | None = None,
                        fixed_url: str | None = None) -> int:
    rng = rng or random.Random()
    done = 0
    if fixed_url:
        urls = [fixed_url]
    else:
        pool = list(actor.profile.preferred_sites) or []
        pool = [u if u.startswith("http") else f"https://{u}/" for u in pool]
        pool.extend(DECOY_SITES)
        urls = rng.sample(pool, k=min(n, len(pool)))

    for url in urls:
        try:
            await actor.page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        except Exception:
            continue
        await actor.page.wait_for_timeout(rng.uniform(1500, 3500))
        await actor.scroll(rng.uniform(200, 800))
        await actor.read(rng.randint(60, 180))
        await actor.scroll(rng.uniform(200, 600))
        done += 1
    return done
