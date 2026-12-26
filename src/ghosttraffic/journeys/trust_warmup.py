"""Trust warmup — v0.12.88.

Before hitting the campaign target, do ONE low-risk Google homepage
visit. This gives the session:
  - Real Google cookies (NID, 1P_JAR)
  - TLS session ticket for google.com
  - Referrer chain priming
  - Natural "entry cycle" that detectors see on real users

Cost: ~3 seconds per session. Benefit: dramatically reduces the
"direct navigation" signal that enterprise bot filters weight heavily.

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
