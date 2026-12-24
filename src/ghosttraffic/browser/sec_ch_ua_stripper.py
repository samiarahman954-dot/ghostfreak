"""Strip Chromium-engine's auto-sent Sec-CH-UA headers for profiles
that pretend to be Safari, iOS Safari, or Firefox. Our underlying
engine is Chromium, so Playwright/Chromium silently emits
"Sec-CH-UA: Chromium;v=161, Not;A=Brand;v=24" on every request —
visible in sitepulse + any behavioral analytics as a UA mismatch
signal. Fix: a route hook strips the whole Sec-CH-UA family before
the request goes out, matching what a real Safari/Firefox session
would emit (none)."""
from __future__ import annotations

import logging

from ghosttraffic.db.models import Profile

log = logging.getLogger(__name__)

_STRIP = frozenset({
    "sec-ch-ua",
    "sec-ch-ua-mobile",
    "sec-ch-ua-platform",
    "sec-ch-ua-platform-version",
    "sec-ch-ua-full-version",
    "sec-ch-ua-full-version-list",
    "sec-ch-ua-arch",
    "sec-ch-ua-bitness",
    "sec-ch-ua-model",
    "sec-ch-ua-wow64",
    "sec-ch-ua-form-factor",
    "sec-ch-ua-form-factors",
})


def should_strip(profile: Profile) -> bool:
    """Non-Chromium profiles have no Client Hints at all."""
    return profile.browser.value in ("safari", "safari_ios", "firefox")


async def install(context, profile: Profile) -> None:
    """Install the stripper on this context. No-op for Chromium
    profiles, which legitimately send these headers."""
    if not should_strip(profile):
        return

    async def _route(route):
        try:
            headers = {
                k: v for k, v in route.request.headers.items()
                if k.lower() not in _STRIP
            }
            await route.continue_(headers=headers)
        except Exception as e:
            # If anything goes wrong, let the request through unchanged
            # rather than break the session.
            log.debug("sec-ch-ua strip route failed: %r", e)
            try:
                await route.continue_()
            except Exception:
                pass

    await context.route("**/*", _route)
