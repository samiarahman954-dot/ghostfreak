from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from patchright.async_api import Browser, BrowserContext, Page, async_playwright

from ghosttraffic.browser import resource_blocker, sec_ch_ua_stripper
from ghosttraffic.browser.fingerprint import derive
from ghosttraffic.browser.launcher import context_options, launch_args, executable_path
from ghosttraffic.browser.state_store import StateStore
from ghosttraffic.browser.stealth import build_init_script
from ghosttraffic.db.models import Profile
from ghosttraffic.proxies.models import ProxyLease

log = logging.getLogger(__name__)


class BrowserSession:
    def __init__(self, page: Page, context: BrowserContext,
                 profile: Profile, lease: ProxyLease | None) -> None:
        self.page = page
        self.context = context
        self.profile = profile
        self.lease = lease


class BrowserController:
    def __init__(self, state_store: StateStore | None = None,
                 headless: bool = True,
                 ram_lite: bool | None = None,
                 resource_block_mode: str | None = None) -> None:
        self.store = state_store or StateStore()
        self.headless = headless
        # Resolve RAM-lite / blocker modes once from env so a mid-run env
        # mutation doesn't flip behavior between sessions of the same pool.
        if ram_lite is None:
            ram_lite = os.environ.get("GT_RAM_MODE", "auto").lower() == "low"
        self.ram_lite = ram_lite
        # v0.12.107 — default is OFF regardless of RAM mode. Earlier
        # builds flipped the blocker to "balanced" whenever GT_RAM_MODE=low,
        # a hidden coupling that stubbed ad-creative images (host not in
        # AD_NETWORK_HOSTS) to 1x1 PNG → empty "Advertisement" slot.
        # Chef sets GT_RESOURCE_BLOCK_MODE explicitly ("ad_safe" is the
        # safest non-off mode for monetized runs).
        self.resource_block_mode = resource_block_mode or os.environ.get(
            "GT_RESOURCE_BLOCK_MODE", "off",
        )

    @asynccontextmanager
    async def session(self, profile: Profile,
                      lease: ProxyLease | None = None,
                      allow_hosts: list[str] | None = None,
                      ) -> AsyncIterator[BrowserSession]:
        """Open a stealth browser session.

        `allow_hosts`: hostnames that pass the resource blocker untouched
        (images/fonts/media). The target site MUST be here or its ad slots
        render empty — the blocker stubs images to 1x1 PNG, which kills
        creatives served from the publisher CDN.
        """
        fp = derive(profile)
        init_js = build_init_script(profile, fp)
        stored_state = self.store.load(str(profile.id))
        opts = context_options(profile, lease, storage_state=stored_state)
        args = launch_args(profile, ram_lite=self.ram_lite)
        exe = executable_path(profile)

        async with async_playwright() as pw:
            launch_kw: dict = dict(
                headless=self.headless, args=args,
                ignore_default_args=["--enable-automation"],
            )
            if exe:
                launch_kw["executable_path"] = exe
            browser: Browser = await pw.chromium.launch(**launch_kw)
            ctx: BrowserContext = await browser.new_context(**opts)
            await ctx.add_init_script(init_js)
            # Strip Sec-CH-UA family headers for Safari/iOS/Firefox
            # profiles — Chromium engine auto-sends them even when the
            # UA says otherwise, and sitepulse/any analytics would flag
            # "Chromium brand under Safari UA" as a bot tell.
            await sec_ch_ua_stripper.install(ctx, profile)
            # Block heavy resources on every request after context setup so
            # the init script still fires on the main doc. Target hosts
            # are always whitelisted: their images are the ad creatives.
            if self.resource_block_mode and self.resource_block_mode != "off":
                await resource_blocker.install(
                    ctx, mode=self.resource_block_mode,
                    allow_hosts=allow_hosts or [],
                )
            page: Page = await ctx.new_page()
            # v0.12.95: pre-seed cursor position inside viewport before any
            # navigation. Real users always have a cursor somewhere BEFORE
            # a page loads; a clean cursor-at-0,0 state + instant action is
            # a known PerimeterX/DataDome heuristic for synthetic traffic.
            try:
                import random as _r
                _rng = _r.Random()
                vp = page.viewport_size or {"width": 1280, "height": 800}
                cx = vp["width"] * _rng.uniform(0.2, 0.8)
                cy = vp["height"] * _rng.uniform(0.2, 0.8)
                await page.mouse.move(cx, cy, steps=_rng.randint(6, 14))
            except Exception:
                pass
            try:
                yield BrowserSession(page=page, context=ctx,
                                      profile=profile, lease=lease)
            finally:
                try:
                    state = await ctx.storage_state()
                    self.store.save(str(profile.id), state)
                except Exception as e:
                    log.warning("storage_state save failed for %s: %r",
                                profile.id, e)
                await ctx.close()
                await browser.close()
