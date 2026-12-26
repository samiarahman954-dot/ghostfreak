"""Multi-hop referrer chains. Instead of landing directly on the target from
a Google SERP, pass through 1-2 intermediate pages. Makes the funnel look
like a real research flow: Google → Medium article → target."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Hop:
    url: str
    dwell_ms: tuple[int, int]        # (min, max) wait on this hop before next


_ARTICLE_HOSTS = [
    ("medium.com",      "/@consumerweekly/the-best-of-the-year"),
    ("www.quora.com",   "/What-should-I-pick-in-2026"),
    ("blog.g2.com",     "/top-picks-this-month"),
    ("en.wikipedia.org","/wiki/Consumer_product"),
    ("www.reddit.com",  "/r/BuyItForLife/top"),
]


def build_chain(depth: int, rng: random.Random | None = None) -> list[Hop]:
    """`depth=0` returns empty (no warmup). `depth=1` adds one article hop.
    `depth=2` adds article + category-page. Max 3 to keep session time sane."""
    rng = rng or random.Random()
    depth = max(0, min(3, int(depth)))
    if depth == 0:
        return []
    hops: list[Hop] = []
    for _ in range(depth):
        host, slug = rng.choice(_ARTICLE_HOSTS)
        hops.append(Hop(url=f"https://{host}{slug}",
                        dwell_ms=(2_500, 6_000)))
    return hops


async def walk_chain(actor, hops: list[Hop],
                     rng: random.Random | None = None) -> None:
    """Visit each hop in order. Failures on any single hop are swallowed —
    the chain is cosmetic, the target visit is what matters.
    v0.12.96: settle after loop so the entry step's goto doesn't race
    with trailing redirects from the last hop."""
    rng = rng or random.Random()
    walked = False
    for h in hops:
        try:
            await actor.page.goto(h.url, wait_until="domcontentloaded",
                                   timeout=30_000)
            walked = True
            await actor.page.wait_for_timeout(rng.randint(*h.dwell_ms))
            # Light scroll to make the hop look read, not bot-flashed
            try:
                await actor.scroll(rng.uniform(150, 400))
            except Exception:
                pass
        except Exception:
            continue
    if walked:
        try:
            await actor.page.wait_for_load_state("domcontentloaded",
                                                  timeout=5_000)
        except Exception:
            pass
        try:
            await actor.page.wait_for_timeout(400)
        except Exception:
            pass
        try:
            await actor.page.evaluate("() => { window.stop(); }")
        except Exception:
            pass
