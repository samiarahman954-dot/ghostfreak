from __future__ import annotations

import logging
import os
import random

from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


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


def _direct_mode() -> bool:
    return os.environ.get("GT_DIRECT_MODE", "") in {"1", "true", "yes"}


async def browse_decoys(actor: Actor, *, n: int,
                        rng: random.Random | None = None,
                        fixed_url: str | None = None) -> int:
    rng = rng or random.Random()

    # Explicit opt-out only. Direct mode no longer disables warmup — we
    # still want realistic entry patterns; we just tighten the dwell
    # time (below) so a fresh chef isn't watching Pinterest for 3 min.
    skip = os.environ.get("GT_WARMUP_SKIP", "").strip() in {"1", "true", "yes"}
    if skip and not fixed_url:
        log.info("warmup skipped (GT_WARMUP_SKIP=1)")
        return 0

    done = 0
    if fixed_url:
        urls = [fixed_url]
    else:
        pool = list(actor.profile.preferred_sites) or []
        pool = [u if u.startswith("http") else f"https://{u}/" for u in pool]
        pool.extend(DECOY_SITES)
        urls = rng.sample(pool, k=min(n, len(pool)))

    # Dwell time on each decoy, in seconds. Default 12-25s per decoy —
    # enough for realism (page loaded, scrolled, left) but not so long
    # chef thinks the session is stuck. Override per-environment:
    #   GT_WARMUP_DWELL_MIN / GT_WARMUP_DWELL_MAX
    try:
        dwell_min = int(os.environ.get("GT_WARMUP_DWELL_MIN", "12"))
        dwell_max = int(os.environ.get("GT_WARMUP_DWELL_MAX", "25"))
    except ValueError:
        dwell_min, dwell_max = 12, 25
    dwell_min = max(1, dwell_min)
    dwell_max = max(dwell_min, dwell_max)

    for url in urls:
        try:
            await actor.page.goto(url, wait_until="domcontentloaded",
                                   timeout=15_000)
        except Exception as e:
            log.info("warmup: skipping %s (%s)", url, e)
            continue
        await actor.page.wait_for_timeout(rng.uniform(1500, 3500))
        try:
            await actor.scroll(rng.uniform(200, 800))
            await actor.read(rng.randint(dwell_min, dwell_max))
            await actor.scroll(rng.uniform(200, 600))
        except Exception as e:
            log.info("warmup: dwell interrupted on %s (%s)", url, e)
        done += 1
    return done
