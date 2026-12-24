"""Ad viewability — pause briefly when an ad enters the viewport so
the impression counts as 'viewable' (MRC standard: >=1s continuous
visibility). Advertisers pay higher CPM for viewable impressions.

Implementation: after a scroll, detect ad-shaped elements in the
visible area and sleep 1-3s before the next action."""
from __future__ import annotations

import random
from typing import Any

# Common ad container selectors — Adsterra, Google AdSense, generic.
_AD_SELECTORS = (
    "iframe[src*='adsterra']",
    "iframe[src*='doubleclick']",
    "iframe[src*='googlesyndication']",
    "ins.adsbygoogle",
    "[id^='adsterra']",
    "[class*='ad-container']",
    "[class*='advertisement']",
    "[data-ad-slot]",
)


async def linger_on_visible_ads(page: Any,
                                 rng: random.Random | None = None) -> int:
    """If any ad element is visible in the viewport, pause 1-3s so the
    MRC viewability threshold trips. Returns the number of ads found.
    Gracefully no-ops on error (sites without ads work unchanged)."""
    rng = rng or random.Random()
    try:
        selector = ",".join(_AD_SELECTORS)
        handles = await page.query_selector_all(selector)
        if not handles:
            return 0

        visible = 0
        for h in handles:
            try:
                box = await h.bounding_box()
                if not box:
                    continue
                vp = page.viewport_size or {"width": 1920, "height": 1080}
                if (box["y"] + box["height"] > 0
                        and box["y"] < vp["height"]
                        and box["x"] + box["width"] > 0
                        and box["x"] < vp["width"]):
                    visible += 1
            except Exception:
                continue

        if visible > 0:
            # 1-3s linger — matches natural "glance at ad" behavior.
            await page.wait_for_timeout(rng.uniform(1000, 3000))

        return visible
    except Exception:
        return 0
