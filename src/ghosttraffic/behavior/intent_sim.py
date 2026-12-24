"""Multi-page browsing + shopping intent simulation.

Gap #8 (multi-page): real users hit a site, read, then click 1-3 more
internal pages before leaving. Adsterra scores "pages per session" as a
quality signal — 1.0 pages/session reads as bot; 2.5+ reads as engaged
visitor and lifts CPM 15-25%.

Gap #4 (shopping intent): on commerce / comparison sites (finance,
insurance, loans, VPN reviews), real users scan multiple options, hover
comparison cells, use the on-site search. These micro-interactions tell
the ad network "this visitor has buyer intent" — the top CPM tier in
real-time bidding.

Both are safe: we never click ads, never submit forms with sensitive
data, never leave the target hostname. We stay inside the site."""
from __future__ import annotations

import logging
import os
import random
from typing import TYPE_CHECKING
from urllib.parse import urlparse

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


# Search terms a "shopper" on a finance / tech-review site would type.
# No personal data, no account numbers, no addresses. Generic keywords
# the site's own search would plausibly answer.
_SHOPPING_TERMS = [
    "best deal", "comparison", "review", "rates", "2026", "guide",
    "how to", "pros and cons", "cheapest", "top rated", "vs", "alternative",
]


def _intent_sim_enabled() -> bool:
    return os.environ.get("GT_INTENT_SIM", "1") in {"1", "true", "yes"}


def _multi_page_enabled() -> bool:
    return os.environ.get("GT_MULTI_PAGE", "1") in {"1", "true", "yes"}


async def collect_internal_links(actor: "Actor", *,
                                  current_host: str,
                                  limit: int = 20) -> list[str]:
    """Return href URLs on the current page that point to the same host
    and look like real content (not login, cart, mailto, tel, anchors)."""
    try:
        hrefs = await actor.page.evaluate("""
            () => Array.from(document.querySelectorAll('a[href]'))
                    .slice(0, 200)
                    .map(a => a.href)
                    .filter(h => h && !h.startsWith('mailto:')
                                     && !h.startsWith('tel:')
                                     && !h.startsWith('javascript:')
                                     && !h.includes('#'))
        """)
    except Exception as e:
        log.debug("intent_sim: link collect failed: %r", e)
        return []

    bad_substrings = ("/login", "/signup", "/logout", "/cart",
                      "/checkout", "/wp-admin", "/wp-login",
                      "/account", "?add-to-cart", "/subscribe")
    out: list[str] = []
    for h in hrefs:
        try:
            host = urlparse(h).hostname or ""
        except Exception:
            continue
        if host != current_host:
            continue
        if any(b in h.lower() for b in bad_substrings):
            continue
        if h not in out:
            out.append(h)
        if len(out) >= limit:
            break
    return out


async def browse_additional_pages(actor: "Actor", *,
                                    pages_min: int = 1,
                                    pages_max: int = 3,
                                    dwell_min_s: float = 20.0,
                                    dwell_max_s: float = 60.0,
                                    rng: random.Random | None = None
                                    ) -> int:
    """After the main target page, click 1-3 internal links and dwell on
    each. Always returns — uses short timeouts so a slow/missing link
    can't stall the session. Returns number of extra pages visited."""
    if not _multi_page_enabled():
        return 0

    rng = rng or random.Random()
    try:
        current_host = urlparse(actor.page.url).hostname or ""
    except Exception:
        return 0
    if not current_host:
        return 0

    pages_to_visit = rng.randint(pages_min, pages_max)
    visited_hrefs: set[str] = set()
    pages_done = 0

    for _ in range(pages_to_visit):
        links = await collect_internal_links(actor,
                                              current_host=current_host)
        fresh = [h for h in links if h not in visited_hrefs]
        if not fresh:
            break
        target_href = rng.choice(fresh)
        visited_hrefs.add(target_href)

        # Use popad-aware click so sites that intercept the first link
        # click with a popunder still deliver the impression AND the
        # navigation. Falls back to page.goto on sites with no popad.
        try:
            from ghosttraffic.behavior.popad_nav import click_anchor_by_href
            ok = await click_anchor_by_href(actor, target_href, rng=rng)
            if not ok:
                log.info("intent_sim: nav failed to %s", target_href)
                continue
        except Exception as e:
            log.info("intent_sim: skip %s (%s)", target_href, e)
            continue

        # Settle time, then scroll + read.
        await actor.page.wait_for_timeout(rng.uniform(800, 2200))
        try:
            for _ in range(rng.randint(2, 5)):
                vp = actor.page.viewport_size or {"height": 780}
                await actor.scroll(rng.uniform(vp["height"] * 0.3,
                                                vp["height"] * 0.8))
                await actor.page.wait_for_timeout(
                    rng.uniform(600, 1500))
            dwell = rng.uniform(dwell_min_s, dwell_max_s)
            await actor.page.wait_for_timeout(dwell * 1000)
        except Exception as e:
            log.debug("intent_sim: dwell interrupted: %r", e)
        pages_done += 1
        log.info("intent_sim: visited internal page %s", target_href)

    return pages_done


async def simulate_shopping_intent(actor: "Actor", *,
                                     rng: random.Random | None = None
                                     ) -> bool:
    """Micro-interactions that look like a shopper comparing options:
    hover a product / comparison card, try the on-site search box with a
    generic term, scroll a comparison table. All safe, all non-submitting.
    Returns True if at least one intent signal fired."""
    if not _intent_sim_enabled():
        return False
    rng = rng or random.Random()
    did_something = False

    # Signal 1: hover 2-4 "product-ish" elements.
    product_selectors = [
        "article", ".product", ".card", ".comparison",
        "table tr", ".rate-card", ".offer-card", "li.item",
        "h2 a", "h3 a",
    ]
    hovered = 0
    for sel in rng.sample(product_selectors,
                            k=min(4, len(product_selectors))):
        try:
            el = await actor.page.query_selector(sel)
            if not el:
                continue
            box = await el.bounding_box()
            if not box or box["width"] < 20 or box["height"] < 20:
                continue
            await actor.move_to(
                box["x"] + box["width"] / 2,
                box["y"] + box["height"] / 2,
                target_w=box["width"])
            await actor.page.wait_for_timeout(rng.uniform(600, 1800))
            hovered += 1
            did_something = True
            if hovered >= 3:
                break
        except Exception as e:
            log.debug("intent_sim: hover %s failed: %r", sel, e)

    # Signal 2: try the on-site search box (if any). Never submit — just
    # type and clear, so no page nav happens from here. This still fires
    # oninput/onchange handlers the fraud model watches.
    search_selectors = [
        'input[type="search"]',
        'input[name="s"]',        # WordPress
        'input[name="q"]',
        'input[placeholder*="search" i]',
        'input[aria-label*="search" i]',
    ]
    for sel in search_selectors:
        try:
            el = await actor.page.query_selector(sel)
            if not el:
                continue
            term = rng.choice(_SHOPPING_TERMS)
            await el.click()
            await actor.page.wait_for_timeout(rng.uniform(200, 500))
            await el.type(term, delay=rng.randint(80, 180))
            await actor.page.wait_for_timeout(rng.uniform(800, 1800))
            # Clear — never submit.
            await el.fill("")
            did_something = True
            log.info("intent_sim: typed search term %r", term)
            break
        except Exception as e:
            log.debug("intent_sim: search %s failed: %r", sel, e)
            continue

    return did_something
