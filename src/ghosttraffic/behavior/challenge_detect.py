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
    # Cloudflare family
    "challenges.cloudflare.com",
    "challenge-platform",
    "/cdn-cgi/challenge",
    # DataDome
    "geo.captcha-delivery.com",
    "ct.captcha-delivery.com",
    "js.datadome.co",
    # hCaptcha + reCAPTCHA
    "hcaptcha.com/captcha",
    "google.com/recaptcha",
    "google.com/sorry/index",
    "www.google.com/recaptcha",
    # Akamai BM
    "akamaihd.net/akamai/bot",
    "akamaized.net/akam/",
    "/_sec/cf-scripts/",
    # PerimeterX / HUMAN
    "px-cdn.net",
    "px-cloud.net",
    "perimeterx.net",
    "px-client.net",
    "humansecurity.com",
    "/_Incapsula_Resource",
    # Imperva Incapsula
    "incapsula.com/_Incapsula",
    # Radware
    "radwarebotmanager.com",
    # v0.12.109 — Shape Security / F5 Shape Defense
    "shapesecurity.com",
    "shape-security.com",
    "f5.com/products/shape",
    # v0.12.109 — Kasada
    "ips.kasada.io",
    ".kasada.io/ips/",
    "/_kasada/",
    # v0.12.109 — Reblaze
    "reblaze.io",
    ".rbzid",
    # v0.12.109 — Arkose Labs / FunCaptcha
    "arkoselabs.com",
    "funcaptcha.com",
    "/fc/api/",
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
    # v0.12.109 — additional vendor-specific text
    "one more step",
    "additional security check required",
    "please enable javascript and cookies",
    "automated access",
    "suspicious activity detected",
    "pardon our interruption",
    "ip address has been temporarily blocked",
    "request blocked",
    "please solve the puzzle",
    "sorry, you have been blocked",
    "ddos protection by",
    "bot protection",
    "security check in progress",
)


# v0.12.109 — vendor-specific DOM signatures. Some detectors inject
# marker divs / scripts under predictable selectors even when URL
# and visible text don't give it away (iframe-hidden challenges).
_VENDOR_DOM_SELECTORS = (
    ("cloudflare_turnstile",  'div.cf-turnstile, iframe[src*="challenges.cloudflare.com"]'),
    ("datadome",              '#datadome-captcha, div[class*="datadome"], iframe[src*="captcha-delivery"]'),
    ("perimeterx",            'div#px-captcha, div[data-px]'),
    ("hcaptcha",              'div.h-captcha, iframe[src*="hcaptcha.com"]'),
    ("recaptcha",             'div.g-recaptcha, iframe[src*="recaptcha"]'),
    ("arkose",                'div[id*="FunCaptcha"], iframe[src*="arkoselabs"]'),
    ("kasada",                'script[src*="kasada"], iframe[src*="kasada"]'),
    ("shape",                 'script[src*="shape"], script[src*="/_sec/"]'),
    ("akamai_bm",             'script[src*="/_bm/"], script[src*="akam"]'),
)


# v0.12.109 — challenge kind → solver family. Used by runner to route
# to the right 3rd-party solver. "unsolvable" means no solver provider
# covers it well as of writing; session aborts fast.
CHALLENGE_SOLVER_MAP = {
    "cloudflare_turnstile": "capsolver",   # or 2captcha
    "datadome":             "capsolver",   # best coverage
    "recaptcha":            "2captcha",
    "hcaptcha":             "2captcha",
    "arkose":               "capsolver",
    "perimeterx":           "capsolver",
    "kasada":               "unsolvable",
    "shape":                "unsolvable",
    "akamai_bm":            "unsolvable",
}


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
    # v0.12.109 — DOM-signature probe. Some challenges inject hidden
    # marker elements even when URL/title/visible-text don't flag.
    try:
        for name, sel in _VENDOR_DOM_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el:
                    return f"dom_match:{name}"
            except Exception:
                continue
    except Exception:
        pass
    return None
