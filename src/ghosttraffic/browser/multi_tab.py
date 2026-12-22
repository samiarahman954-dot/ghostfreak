"""Multi-tab session orchestrator.

Real users keep 3-10 tabs open. Our sessions used to run in a single tab,
which is a weak signal on fingerprint stacks that count `window.length`
or browsing context siblings. This primitive opens 1-2 background tabs
during the session to known-innocuous sites, keeps them idle, and closes
them at session end.

Called from the worker before the main target navigation. The background
tabs share the session context (same cookies, same fingerprint) so they
look like genuine simultaneous browsing by the same person."""
from __future__ import annotations

import asyncio
import logging
import random
from typing import TYPE_CHECKING

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext


_BG_SITES = [
    "about:blank",
    "https://www.wikipedia.org/",
    "https://www.weather.com/",
    "https://news.ycombinator.com/",
]


async def open_background_tabs(context: "BrowserContext", *,
                                n: int = 2) -> list:
    """Open `n` background tabs, navigate each to a neutral site, leave
    them idle. Returns the list of opened pages so the caller can close
    them."""
    if n <= 0:
        return []
    pages = []
    for i in range(n):
        try:
            p = await context.new_page()
            url = random.choice(_BG_SITES)
            if url != "about:blank":
                try:
                    await p.goto(url, timeout=15000,
                                 wait_until="domcontentloaded")
                except Exception as e:
                    log.debug("multi_tab bg nav fail %s: %r", url, e)
            pages.append(p)
            # Stagger opens 0.5-2s apart like a human cmd+T'ing
            await asyncio.sleep(random.uniform(0.5, 2.0))
        except Exception as e:
            log.warning("multi_tab: new_page failed: %r", e)
    return pages


async def close_background_tabs(pages: list) -> None:
    for p in pages:
        try:
            await p.close()
        except Exception:
            pass
