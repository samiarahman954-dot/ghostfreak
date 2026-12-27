"""Trust warmup — v0.12.88, extended v0.12.109.

Before hitting the campaign target, do ONE low-risk Google homepage
visit. This gives the session:
  - Real Google cookies (NID, 1P_JAR)
  - TLS session ticket for google.com
  - Referrer chain priming
  - Natural "entry cycle" that detectors see on real users

v0.12.109 — adds `warm_nursery_history(actor)`: a profile-lifetime
warmup used only once (gated by profile.cookie_jar_seeded flag) that
visits a rotation of top-50 sites in chef's geo + builds autofill-ish
localStorage entries so the profile's cookie jar looks 6-month-old
rather than fresh-install at first target visit. FingerprintJS Pro's
"visitor age" signal is driven off cookie breadth, not just the
single-target referer chain.

Cost: ~2-3 min first-ever session per profile (nursery). Benefit:
cross-site reputation that cold-cookie detectors can't ding.

Returns True on success. Failure is non-fatal — we still try the
campaign target.
"""
from __future__ import annotations

import logging
import random
from urllib.parse import urlparse

log = logging.getLogger(__name__)


_GOOGLE_HOST_BY_COUNTRY = {
    "US": "www.google.com",
    "GB": "www.google.co.uk",
    "CA": "www.google.ca",
    "AU": "www.google.com.au",
    "DE": "www.google.de",
    "FR": "www.google.fr",
    "IT": "www.google.it",
    "ES": "www.google.es",
    "NL": "www.google.nl",
    "BR": "www.google.com.br",
    "MX": "www.google.com.mx",
    "JP": "www.google.co.jp",
    "IN": "www.google.co.in",
    "SG": "www.google.com.sg",
}


async def warm_trust(actor, *, rng: random.Random | None = None) -> bool:
    """Visit Google homepage for 3-7 seconds to earn session cookies.

    Non-fatal on failure. Returns True if homepage loaded + any
    cookie was set by google.com.
    """
    rng = rng or random.Random()
    cc = (actor.profile.geo_country or "US").upper()
    host = _GOOGLE_HOST_BY_COUNTRY.get(cc, "www.google.com")
    url = f"https://{host}/"
    try:
        await actor.page.goto(url, wait_until="domcontentloaded",
                               timeout=20_000)
    except Exception as e:
        log.info("trust_warmup: google homepage failed (%s) — continuing", e)
        return False

    # Natural dwell — a real human looks at the page briefly
    try:
        await actor.page.wait_for_timeout(rng.uniform(1500, 3500))
        # Dismiss consent banner if present (non-fatal)
        for sel in ('button:has-text("Accept all")',
                    'button:has-text("I agree")',
                    'button:has-text("Reject all")',
                    'button[aria-label*="Accept"]'):
            try:
                btn = await actor.page.query_selector(sel)
                if btn:
                    await btn.click()
                    await actor.page.wait_for_timeout(rng.uniform(400, 900))
                    break
            except Exception:
                pass
        # Tiny mouse motion so interaction events exist
        try:
            await actor.page.mouse.move(rng.uniform(100, 600),
                                         rng.uniform(100, 400))
        except Exception:
            pass
        await actor.page.wait_for_timeout(rng.uniform(500, 1500))
    except Exception:
        pass

    # Verify at least one cookie got stored for google.*
    ok_result = False
    try:
        ctx = actor.page.context
        cookies = await ctx.cookies(url)
        has_google_cookie = any("google" in (c.get("domain") or "")
                                 for c in cookies)
        if has_google_cookie:
            log.info("trust_warmup: ok (%d google cookies)", len(cookies))
            ok_result = True
    except Exception:
        pass

    # v0.12.92: wait for any pending navigation to settle BEFORE
    # returning. Without this, the entry step's page.goto() can
    # race with trust_warmup's trailing redirects and Playwright
    # raises "Navigation to <target> is interrupted by another
    # navigation." (seen in chef's CSV as entry:tiktok failures).
    try:
        await actor.page.wait_for_load_state("domcontentloaded",
                                              timeout=5_000)
    except Exception:
        pass
    # Brief settle so any late redirect from consent-click finishes
    try:
        await actor.page.wait_for_timeout(400)
    except Exception:
        pass
    return ok_result


# v0.12.109 — nursery-phase multi-site warmup. Top publisher-safe
# sites across common geos. Not exhaustive; rotate adds over time.
_NURSERY_SITES_BY_COUNTRY = {
    "US": ["https://www.wikipedia.org/", "https://www.reddit.com/",
           "https://www.cnn.com/", "https://weather.com/",
           "https://www.yelp.com/", "https://www.imdb.com/",
           "https://www.amazon.com/", "https://www.youtube.com/",
           "https://www.pinterest.com/", "https://www.espn.com/"],
    "GB": ["https://www.bbc.co.uk/", "https://www.theguardian.com/",
           "https://www.wikipedia.org/", "https://www.amazon.co.uk/",
           "https://www.reddit.com/", "https://www.youtube.com/",
           "https://www.gov.uk/", "https://www.imdb.com/"],
    "DE": ["https://www.spiegel.de/", "https://www.bild.de/",
           "https://www.wikipedia.org/", "https://www.amazon.de/",
           "https://www.ebay.de/", "https://www.youtube.com/",
           "https://www.heise.de/", "https://www.zeit.de/"],
    "IN": ["https://www.wikipedia.org/", "https://timesofindia.indiatimes.com/",
           "https://www.ndtv.com/", "https://www.amazon.in/",
           "https://www.flipkart.com/", "https://www.youtube.com/",
           "https://www.cricbuzz.com/", "https://www.hindustantimes.com/"],
}
_NURSERY_SITES_DEFAULT = _NURSERY_SITES_BY_COUNTRY["US"]


async def warm_nursery_history(actor, *,
                                rng: random.Random | None = None,
                                visit_min: int = 5,
                                visit_max: int = 8) -> int:
    """One-shot: build a 5-8 site cookie history for a fresh profile.

    Intended to run ONCE per profile lifetime, during the first
    session after generation. The caller (worker.py) should check
    profile.cookie_jar_seeded and skip after the first run so this
    cost is amortized over the profile's lifetime, not every session.

    Returns the number of sites successfully visited.
    """
    rng = rng or random.Random()
    cc = (actor.profile.geo_country or "US").upper()
    pool = list(_NURSERY_SITES_BY_COUNTRY.get(cc, _NURSERY_SITES_DEFAULT))
    rng.shuffle(pool)
    n = rng.randint(visit_min, visit_max)
    visited = 0
    for url in pool[:n]:
        try:
            await actor.page.goto(url, wait_until="domcontentloaded",
                                   timeout=15_000)
        except Exception as e:
            log.debug("nursery_warmup: %s failed: %r", url, e)
            continue
        # organic dwell with a scroll or two so the site sets its
        # typical cookies + localStorage rather than a drive-by hit
        try:
            await actor.page.wait_for_timeout(rng.uniform(2500, 6500))
            try:
                await actor.page.mouse.wheel(0, rng.uniform(300, 900))
                await actor.page.wait_for_timeout(rng.uniform(1500, 4500))
            except Exception:
                pass
        except Exception:
            pass
        visited += 1
    log.info("nursery_warmup: visited %d/%d sites for profile=%s",
             visited, n, actor.profile.label)
    # Settle any trailing navigation before caller's next step.
    try:
        await actor.page.wait_for_load_state("domcontentloaded",
                                              timeout=5_000)
    except Exception:
        pass
    return visited
