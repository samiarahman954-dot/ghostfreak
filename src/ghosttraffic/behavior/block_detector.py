"""Block page / security challenge detector.

Tough sites (Reddit, Cloudflare-enterprise, Akamai) respond with a
block or challenge page instead of the real content. Amader bot
can't bypass them, but can DETECT them — mark the session failed
early, don't waste 90-300s dwelling on a block page.

Tightened patterns to avoid false positives on Google/Bing consent
pages (they contain generic forms, not actual blocks). Returns a
reason string if blocked, None if the page looks OK."""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

# Tightened block signals — must be UNAMBIGUOUS block indicators,
# not generic form or button text that appears on legitimate pages.
_BLOCK_TITLES = (
    "blocked by",                # explicit block
    "access denied",             # explicit deny
    "just a moment...",          # Cloudflare challenge page exact
    "attention required! | cloudflare",  # Cloudflare IUAM exact
    "verifying you are human",   # hCaptcha / bot test
    "are you a robot",           # reCAPTCHA invisible fail
    "please verify you're a human",
)

_BLOCK_BODY_PATTERNS = (
    "you've been blocked by",       # Reddit explicit
    "blocked by network security",  # Reddit full phrase
    "cf-challenge-form",            # Cloudflare form id (not generic)
    "cf_chl_opt",                   # Cloudflare challenge options
    "/cdn-cgi/challenge-platform",  # Cloudflare challenge URL
    "window.__cf_chl_opt",          # Cloudflare JS global
    "px-captcha-overlay",           # PerimeterX overlay
    "datadome-captcha",             # DataDome challenge
    "/_incapsula_resource",         # Incapsula marker
    "akamai-sec",                   # Akamai sec page
    "please enable cookies to continue",  # bot-test redirect
    "detected unusual traffic from your computer",  # Google unusual
)

_BLOCK_URL_FRAGMENTS = (
    "/?solution=",                  # Reddit challenge URL
    "&jsc_challenge=",              # Reddit js challenge
    "/cdn-cgi/challenge-platform",  # Cloudflare
    "/_incapsula_resource",         # Incapsula
    "/px/captcha",                  # PerimeterX
    "/datadome-captcha",            # DataDome
    "/geo.captcha-delivery.com",    # DataDome delivery
    "/sorry/index",                 # Google "sorry" bot wall
)


async def detect_block(page: Any) -> str | None:
    """Scan the current page for block / challenge indicators.
    Returns a short reason string on hit, None if clean.

    False-positive hardening:
      - Title patterns require full substring match of known blocks
      - Body patterns require unique markers (e.g. cf-challenge-form,
        not generic "form"); plain "recaptcha" / "hcaptcha" removed
        because sites often preload those scripts without being blocked
      - URL fragments must be in URL path or query, not referer
    """
    try:
        url = (page.url or "").lower()
        for frag in _BLOCK_URL_FRAGMENTS:
            if frag in url:
                return f"url:{frag}"
    except Exception:
        pass

    try:
        title = ((await page.title()) or "").lower()
        for t in _BLOCK_TITLES:
            if t in title:
                return f"title:{t}"
    except Exception:
        pass

    try:
        body_html = await page.content()
        low = body_html[:30_000].lower()  # first 30KB
        for pat in _BLOCK_BODY_PATTERNS:
            if pat in low:
                return f"body:{pat}"
    except Exception:
        pass

    return None


def is_block_reason(reason: str | None) -> bool:
    return bool(reason)
