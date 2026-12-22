"""Cookie warmup.

Fresh profiles' first session has empty cookies — a strong "new device"
signal that some fraud models weight. Before the first actual target
visit for a never-before-used profile, warm the cookie jar by visiting
2-4 innocuous sites (news aggregator, Wikipedia, popular blogs) that
set first-party cookies.

Called by the worker only when `profile.total_sessions == 0`. The
browsing itself is a mini-session (shorter dwell, no deep scroll) — just
enough to seed persistent state."""
from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor


# Innocuous, high-trust sites that set first-party cookies and do not
# themselves run heavy fraud fingerprinting against visitors. These are
# the "has browsed before" signals for a fresh profile.
_WARMUP_SITES_BY_COUNTRY: dict[str, list[str]] = {
    "US": ["https://www.wikipedia.org/",
           "https://news.ycombinator.com/",
           "https://www.weather.com/",
           "https://www.reddit.com/r/all/"],
    "GB": ["https://www.bbc.co.uk/",
           "https://www.wikipedia.org/",
           "https://www.theguardian.com/uk",
           "https://www.weather.com/"],
    "DE": ["https://www.wikipedia.org/",
           "https://www.spiegel.de/",
           "https://www.wetter.de/",
           "https://www.heise.de/"],
    "CA": ["https://www.wikipedia.org/",
           "https://www.cbc.ca/",
           "https://www.weather.com/"],
    "AU": ["https://www.wikipedia.org/",
           "https://www.abc.net.au/news",
           "https://www.weather.com/"],
}

_FALLBACK = ["https://www.wikipedia.org/",
             "https://www.weather.com/"]


def pick_warmup_sites(country: str, n: int = 2) -> list[str]:
    pool = _WARMUP_SITES_BY_COUNTRY.get(country.upper(), _FALLBACK)
    n = max(1, min(n, len(pool)))
    return random.sample(pool, n)


async def warmup(actor: "Actor", country: str, *, n: int = 2) -> None:
    """Visit `n` warmup sites in sequence. Each gets a short dwell and a
    light scroll so cookies and local storage populate naturally."""
    sites = pick_warmup_sites(country, n)
    for url in sites:
        try:
            log.info("cookie_warmup: visiting %s", url)
            await actor.navigate(url)
            await actor.dwell(min_s=3, max_s=8)
            await actor.scroll_down(count=random.randint(1, 3))
            await actor.dwell(min_s=2, max_s=5)
        except Exception as e:
            # Never let warmup kill the actual session — log and continue.
            log.warning("cookie_warmup: %s failed: %r", url, e)
