from __future__ import annotations

import logging
import os
import random

from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


# v0.12.86: pruned to low-detection sites only. Removed reddit,
# imdb, quora, pinterest, espn — all use Akamai Bot Manager or
# own enterprise detection and routinely block our warmup visits,
# burning the proxy IP for the real campaign.
DECOY_SITES = (
    "https://www.wikipedia.org/",
    "https://en.wikipedia.org/wiki/Special:Random",
    "https://www.bbc.com/",
    "https://www.theguardian.com/",
    "https://www.cnn.com/",
    "https://www.nytimes.com/",
    "https://www.weather.com/",
    "https://news.ycombinator.com/",
    "https://www.theverge.com/",
    "https://arstechnica.com/",
    "https://techcrunch.com/",
    "https://www.wired.com/",
)

# Sites that block Playwright/residential-proxy traffic on sight.
# Never visit these from a warmup — they waste the proxy IP.
BLOCKED_HOSTS = {
    "etsy.com", "www.etsy.com",
    "amazon.com", "www.amazon.com", "amzn.to",
    "ebay.com", "www.ebay.com",
    "pinterest.com", "www.pinterest.com",
    "quora.com", "www.quora.com",
    "reddit.com", "www.reddit.com",
    "linkedin.com", "www.linkedin.com",
    "imdb.com", "www.imdb.com",
    "booking.com", "www.booking.com",
    "ticketmaster.com", "www.ticketmaster.com",
    "cloudflare.com", "www.cloudflare.com",
    "stubhub.com", "www.stubhub.com",
}


def _is_blocked(url: str) -> bool:
    try:
        from urllib.parse import urlparse
        host = urlparse(url).netloc.lower()
        if host.startswith("www."):
            host = host
        return host in BLOCKED_HOSTS
    except Exception:
        return False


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
        # v0.12.86: drop any URL on the blocked-host list so one old
        # profile with etsy.com in preferred_sites doesn't burn a
        # proxy IP on first warmup.
        pool = [u for u in pool if not _is_blocked(u)]
        if not pool:
            pool = list(DECOY_SITES)  # always have fallback
        urls = rng.sample(pool, k=min(n, len(pool)))

    # Dwell time per decoy site. Mode-aware via quality_mode:
    #   TEST (direct WiFi): 5-12s per decoy, fast chef verification
    #   PROD (proxy):       45-120s per decoy, max realism (IVT<8%)
    from ghosttraffic.behavior.quality_mode import quality
    q = quality()
    dwell_min = q.warmup_dwell_min
    dwell_max = q.warmup_dwell_max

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
