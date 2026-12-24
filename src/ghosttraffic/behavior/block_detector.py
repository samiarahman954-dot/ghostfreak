"""Block page / security challenge detector.

Tough sites (Reddit, Cloudflare-enterprise, Akamai) respond with a
block or challenge page instead of the real content. Amader bot
can't bypass them, but can DETECT them — mark the session failed
early, don't waste 90-300s dwelling on a block page, and auto-
cooldown that entry source so the next session uses a different
one.

Returns a reason string if blocked, None if the page looks OK."""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

# Known block / challenge signals — title + body patterns.
_BLOCK_TITLES = (
    "blocked by",
    "attention required",
    "security check",
    "access denied",
    "request unsuccessful",
    "just a moment",
    "please verify",
    "verifying you are human",
    "are you a robot",
    "challenge-platform",
)

_BLOCK_BODY_PATTERNS = (
    "you've been blocked",
    "network security",
    "cf-challenge",
    "cf_chl_",
    "recaptcha",
    "hcaptcha",
    "challenge-form",
    "unusual activity",
    "automated request",
    "distil_",
    "px-captcha",
    "akam-sec",
    "datadome",
    "perimeterx",
    "incapsula",
)

_BLOCK_URL_FRAGMENTS = (
    "/?solution=",       # Reddit challenge
    "?js_challenge=",    # Reddit js check
    "/cdn-cgi/challenge-platform",  # Cloudflare
    "/_Incapsula_Resource",
    "/px/captcha",
    "/datadome-captcha",
    "/geo.captcha-delivery.com",
)


async def detect_block(page: Any) -> str | None:
    """Scan the current page for block / challenge indicators.
    Returns a short reason string on hit, None if clean."""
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
        low = body_html[:20_000].lower()  # only first 20KB
        for pat in _BLOCK_BODY_PATTERNS:
            if pat in low:
                return f"body:{pat}"
    except Exception:
        pass

    return None


def is_block_reason(reason: str | None) -> bool:
    return bool(reason)
