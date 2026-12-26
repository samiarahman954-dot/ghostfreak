"""Ad viewability helpers.

v0.12.97 — two complementary functions:

1. linger_on_visible_ads(page, rng):
     Passive — if any ad is ALREADY visible in viewport, linger 1-3s.
     Call when you want to NOT scroll but acknowledge visible ads.

2. dwell_on_ads(actor, ...):
     Active — find every ad slot on the page, scroll each into view,
     dwell long enough to pass IntersectionObserver >=1s threshold.
     Call during target dwell to force Adsterra/AdSense/Taboola slots
     to render instead of staying empty.

Chef saw empty "Advertisement" grey placeholder on monetized site —
caused by ad script firing but IntersectionObserver never confirming
visibility, so the ad render callback never fired. dwell_on_ads fixes
this by guaranteeing each slot gets viewport time.
"""
from __future__ import annotations

import logging
import random
from typing import Any

log = logging.getLogger(__name__)


_AD_SELECTORS = [
    # Generic ad container patterns
    '[id*="ad-"]',
    '[id*="ads-"]',
    '[class*="ad-"]',
    '[class*="ads-"]',
    '[class*="banner"]',
    '[class*="sponsor"]',
    '[data-ad]',
    # AdSense
    'ins.adsbygoogle',
    # Adsterra common wrappers
    'div[id^="container-"]',       # Adsterra Direct/Social Bar container
    'div[data-cfasync]',            # Adsterra defers on this
    # Taboola / Outbrain
    '[id*="taboola-"]',
    '[class*="OUTBRAIN"]',
    # v103 Veloz theme (chef's theme) — slots wrapped in .slot and
    # ad only loads when the IntersectionObserver with rootMargin=800
    # fires. Scroll each .slot into view to trigger the fill().
    '.slot[data-slot]',
    '[data-slot]',
    '.slot-box',
    # Iframes that are almost certainly ads
    'iframe[src*="ads"]',
    'iframe[src*="adsterra"]',
    'iframe[src*="doubleclick"]',
    'iframe[src*="googlesyndication"]',
    'iframe[src*="revenuecpmgate"]',
    'iframe[src*="highperformanceformat"]',
]


async def linger_on_visible_ads(page: Any,
                                 rng: random.Random | None = None) -> int:
    """If any ad element is currently visible in viewport, linger 1-3s
    to let its IntersectionObserver callback fire. Does NOT scroll.

    Returns count of visible ads lingered on.
    """
    rng = rng or random.Random()
    try:
        vp = page.viewport_size or {"width": 1280, "height": 800}
    except Exception:
        vp = {"width": 1280, "height": 800}

    # Find the FIRST visible ad across all selectors — we need presence
    # signal, not a full count. A single visible ad slot proves the page
    # has ads to render, enough to trigger the linger behavior.
    visible_count = 0
    found = False
    for sel in _AD_SELECTORS:
        if found:
            break
        try:
            handles = await page.query_selector_all(sel)
            for h in handles:
                try:
                    box = await h.bounding_box()
                    if not box:
                        continue
                    # Check if any part is in viewport
                    if (box["y"] + box["height"] > 0 and
                        box["y"] < vp["height"] and
                        box["x"] + box["width"] > 0 and
                        box["x"] < vp["width"] and
                        box["width"] > 20 and box["height"] > 20):
                        visible_count = 1
                        found = True
                        break
                except Exception:
                    continue
        except Exception:
            continue

    if visible_count:
        try:
            await page.wait_for_timeout(rng.randint(1000, 3000))
        except Exception:
            pass

    return visible_count


_FIND_JS = """
(selectors) => {
  const seen = new Set();
  const out = [];
  for (const sel of selectors) {
    try {
      const els = document.querySelectorAll(sel);
      for (const el of els) {
        if (seen.has(el)) continue;
        seen.add(el);
        const rect = el.getBoundingClientRect();
        if (rect.width < 50 || rect.height < 50) continue;
        out.push({
          selector: sel,
          top: rect.top + window.scrollY,
          height: rect.height,
        });
      }
    } catch (e) {}
  }
  // Sort by position so we scroll through them top-to-bottom
  out.sort((a, b) => a.top - b.top);
  return out;
}
"""


async def dwell_on_ads(actor: Any, max_slots: int = 4,
                        per_slot_seconds: float = 2.0) -> int:
    """Scroll through ad slots on the current page, dwelling on each so
    IntersectionObserver ticks. Returns count of slots visited.
    Unlike linger_on_visible_ads, this one actively SCROLLS to each
    slot so hidden ads come into view."""
    try:
        slots = await actor.page.evaluate(_FIND_JS, _AD_SELECTORS)
    except Exception as e:
        log.debug("dwell_on_ads: find failed %r", e)
        return 0

    if not slots:
        return 0

    visited = 0
    for slot in slots[:max_slots]:
        try:
            # Scroll slot into viewport center
            top = int(slot["top"])
            height = int(slot["height"])
            vp = actor.page.viewport_size or {"height": 800}
            target_scroll = max(0, top - (vp["height"] // 2) + (height // 2))
            await actor.page.evaluate(
                "(y) => window.scrollTo({top: y, behavior: 'smooth'})",
                target_scroll,
            )
            # IntersectionObserver fires >=1s after visibility; give 2s
            await actor.page.wait_for_timeout(int(per_slot_seconds * 1000))
            visited += 1
        except Exception:
            continue

    return visited
