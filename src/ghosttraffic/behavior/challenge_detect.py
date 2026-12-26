"""Detect CAPTCHA / challenge pages — v0.12.76.

If a session lands on a Cloudflare / DataDome / hCaptcha challenge
page instead of the target, we should:
  1. ABORT the session (don't click through, don't dwell)
  2. MARK the proxy session as compromised (ask router to rotate)
  3. LOG for operator review

Returns the detected challenge type or None.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from patchright.async_api import Page

log = logging.getLogger(__name__)


_CHALLENGE_URL_PATTERNS = (
    "challenges.cloudflare.com",
    "challenge-platform",
    "/cdn-cgi/challenge",
    "geo.captcha-delivery.com",
    "hcaptcha.com/captcha",
    "google.com/recaptcha",
    "google.com/sorry/index",
    "www.google.com/recaptcha",
    "akamaihd.net/akamai/bot",
    "px-cdn.net",
    "px-cloud.net",
    "perimeterx.net",
    "incapsula.com/_Incapsula",
    "radwarebotmanager.com",
)

_CHALLENGE_TEXT_PATTERNS = (
    "checking your browser",
    "please wait while we verify",
    "verifying you are human",
    "verify you are a human",
    "cloudflare ray id",
    "attention required",
    "access denied",
    "please complete the security check",
    "unusual traffic",
    "we need to verify",
)


async def detect_challenge(page: "Page") -> str | None:
    """Returns a string identifying the challenge type if detected,
    None if the page looks normal.

    Call this right after page.goto() lands — don't bother dwelling
    on a challenge page."""
    try:
        url = (page.url or "").lower()
        for pat in _CHALLENGE_URL_PATTERNS:
            if pat in url:
                return f"url_match:{pat}"
    except Exception:
        pass
    try:
        # Grab title + visible text in one short probe
        title = (await page.title() or "").lower()
        if any(p in title for p in _CHALLENGE_TEXT_PATTERNS):
            return f"title_match:{title[:40]}"
    except Exception:
        pass
    try:
        # Only probe body if nothing else matched. Keep it tiny
        # (100 chars) to avoid blocking on a stuck page.
        body_text = await page.evaluate(
            "() => (document.body ? document.body.innerText || '' : '')"
            ".slice(0, 500).toLowerCase()"
        )
        for p in _CHALLENGE_TEXT_PATTERNS:
            if p in body_text:
                return f"body_match:{p}"
    except Exception:
        pass
    return None
