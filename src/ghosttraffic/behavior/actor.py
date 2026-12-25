from __future__ import annotations

import asyncio
import logging
import random

from patchright.async_api import Page

from ghosttraffic.behavior.mouse import (
    CursorState, bezier_path, jitter_target, steps_for_distance,
)
from ghosttraffic.behavior.read import partition_dwell, typo_plan
from ghosttraffic.behavior.scroll import scroll_chunks
from ghosttraffic.behavior.timing import (
    micro_pause_ms, reading_dwell_ms, type_delay_ms,
)
from ghosttraffic.browser.controller import BrowserSession

log = logging.getLogger(__name__)


class Actor:
    """Human-shaped driver over a Playwright Page. Sources all per-run noise
    from the profile's behavior parameters (mouse_speed_mu/sigma, click_sigma,
    reading_wpm, typing_wpm, scroll_velocity_mu). Mobile profiles tap and
    swipe; desktop profiles mouse-move and wheel-scroll."""

    def __init__(self, session: BrowserSession,
                 rng: random.Random | None = None) -> None:
        self.session = session
        self.page: Page = session.page
        self.profile = session.profile
        self.rng = rng or random.Random()
        self.cursor = CursorState(
            x=self.profile.screen_width / 2.0,
            y=self.profile.screen_height / 2.0,
        )
        self.is_mobile = self.profile.device_type.value == "mobile"

    # --- movement ----------------------------------------------------------

    async def move_to(self, x: float, y: float, *, target_w: float = 40.0) -> None:
        """Move the pointer to (x, y) along a Bezier arc with micro-stops.
        On mobile, just updates the virtual cursor (no hover event sent)."""
        jitter_sigma = max(1.5, self.profile.click_precision_sigma)
        tx, ty = jitter_target(x, y, target_w, jitter_sigma, self.rng)

        if self.is_mobile:
            # touch screens have no hover; keep the virtual pointer for
            # downstream click_element to tap at the right spot
            self.cursor.x, self.cursor.y = tx, ty
            return

        speed = max(200.0, self.rng.gauss(self.profile.mouse_speed_mu,
                                         self.profile.mouse_speed_sigma))
        dist = ((tx - self.cursor.x) ** 2 + (ty - self.cursor.y) ** 2) ** 0.5
        steps = steps_for_distance(dist, speed)
        path = bezier_path((self.cursor.x, self.cursor.y), (tx, ty),
                           self.rng, steps=steps)

        for px, py in path:
            await self.page.mouse.move(px, py)
            # ~16ms per step — browser rAF cadence
            await self.page.wait_for_timeout(self.rng.uniform(10, 22))
        # occasional pause before the click
        if self.rng.random() < 0.35:
            await self.page.wait_for_timeout(micro_pause_ms(self.rng))
        self.cursor.x, self.cursor.y = tx, ty

    # --- clicking ----------------------------------------------------------

    async def click_element(self, selector: str, *, timeout_ms: int = 5000) -> bool:
        try:
            el = await self.page.wait_for_selector(selector, timeout=timeout_ms)
            if not el:
                return False
            await el.scroll_into_view_if_needed(timeout=timeout_ms)
            box = await el.bounding_box()
            if not box:
                # fall back to playwright's own click for off-screen weirdness
                await el.click(timeout=timeout_ms)
                return True
            # v0.12.55: click within element, not at exact center. Real
            # users hit anywhere inside the hit box, and the peak density
            # is center-biased but not point-perfect. Normal distribution
            # with std = quarter-width stays inside with p=0.95.
            ox = self.rng.gauss(0, box["width"] / 4.0)
            oy = self.rng.gauss(0, box["height"] / 4.0)
            # Clamp so we don't miss the element.
            ox = max(-box["width"] * 0.45, min(box["width"] * 0.45, ox))
            oy = max(-box["height"] * 0.45, min(box["height"] * 0.45, oy))
            cx = box["x"] + box["width"] / 2.0 + ox
            cy = box["y"] + box["height"] / 2.0 + oy
            await self.move_to(cx, cy, target_w=box["width"])
            # v0.12.58 — eye-to-hand resting pause before click. Humans
            # finish the mouse motion, then there's a 180-520ms gap
            # while the eye refocuses on the target and motor confirms
            # the click. Zero-gap "arrive → click" is bot-shaped.
            await self.page.wait_for_timeout(self.rng.uniform(180, 520))
            if self.is_mobile:
                await self.page.touch_screen.tap(self.cursor.x, self.cursor.y)
            else:
                # press & release with a human-ish gap
                await self.page.mouse.down()
                await self.page.wait_for_timeout(self.rng.uniform(50, 130))
                await self.page.mouse.up()
                # v0.12.55: 1.5% accidental double-click rate. Real users
                # occasionally double-click when a single was intended —
                # 100% of clicks being perfect-single is bot-shaped.
                if self.rng.random() < 0.015:
                    await self.page.wait_for_timeout(
                        self.rng.uniform(50, 180))
                    await self.page.mouse.down()
                    await self.page.wait_for_timeout(
                        self.rng.uniform(40, 110))
                    await self.page.mouse.up()
            return True
        except Exception as e:
            log.debug("click_element failed selector=%s err=%r", selector, e)
            return False

    # --- scrolling ---------------------------------------------------------

    async def scroll(self, px: float) -> None:
        """Wheel-scroll on desktop, swipe on mobile. Supports negative px."""
        if px == 0:
            return
        if self.is_mobile:
            await self._swipe(px)
            return
        chunks = scroll_chunks(
            px, self.rng,
            mu_per_tick=max(100.0, self.profile.scroll_velocity_mu * 0.35),
            sigma_per_tick=max(40.0, self.profile.scroll_velocity_mu * 0.15),
        )
        for delta, pause_ms in chunks:
            try:
                await self.page.mouse.wheel(0, delta)
            except Exception:
                pass
            await self.page.wait_for_timeout(pause_ms)

    async def _swipe(self, px: float) -> None:
        vp = self.page.viewport_size or {
            "width": self.profile.screen_width,
            "height": self.profile.screen_height,
        }
        start_x = vp["width"] * self.rng.uniform(0.4, 0.6)
        # scrolling DOWN visually = finger moves UP (negative dy)
        direction = -1 if px > 0 else 1
        magnitude = min(abs(px), vp["height"] * 0.75)
        start_y = vp["height"] * (0.70 if direction < 0 else 0.30)
        end_y = start_y + direction * magnitude
        try:
            await self.page.touch_screen.tap(start_x, start_y)  # warm up focus
        except Exception:
            pass
        # playwright has no native swipe; approximate with evaluate dispatching
        # TouchEvents for environments that need them, else mouse.wheel
        try:
            await self.page.evaluate(
                "([dy]) => window.scrollBy({ top: dy, behavior: 'smooth' })",
                [-direction * magnitude],
            )
        except Exception:
            try:
                await self.page.mouse.wheel(0, -direction * magnitude)
            except Exception:
                pass
        await self.page.wait_for_timeout(self.rng.uniform(220, 480))

    # --- reading -----------------------------------------------------------

    async def read(self, seconds: float) -> None:
        """Dwell with occasional micro-moves. Shorter blocks with pauses
        look more like a real reader than a single long sleep."""
        blocks = partition_dwell(seconds, self.rng)
        for block in blocks:
            await self.page.wait_for_timeout(block.dwell_ms)
            for _ in range(block.micro_moves):
                if self.is_mobile:
                    break
                dx = self.rng.gauss(0, 18)
                dy = self.rng.gauss(0, 12)
                nx = max(1.0, min(self.profile.screen_width - 1,
                                  self.cursor.x + dx))
                ny = max(1.0, min(self.profile.screen_height - 1,
                                  self.cursor.y + dy))
                try:
                    await self.page.mouse.move(nx, ny)
                except Exception:
                    pass
                self.cursor.x, self.cursor.y = nx, ny
                await self.page.wait_for_timeout(self.rng.uniform(80, 240))

    # --- typing ------------------------------------------------------------

    async def type_into(self, selector: str, text: str, *,
                        timeout_ms: int = 5000) -> bool:
        try:
            el = await self.page.wait_for_selector(selector, timeout=timeout_ms)
            if not el:
                return False
            box = await el.bounding_box()
            if box:
                cx = box["x"] + box["width"] * self.rng.uniform(0.25, 0.75)
                cy = box["y"] + box["height"] / 2.0
                await self.move_to(cx, cy, target_w=box["width"])
                try:
                    await el.click(timeout=timeout_ms)
                except Exception:
                    pass
            else:
                await el.focus()

            await self.page.wait_for_timeout(self.rng.uniform(150, 420))

            for word in text.split(" "):
                plan = typo_plan(word, self.rng)
                for char, is_typo in plan:
                    await self.page.keyboard.type(
                        char,
                        delay=type_delay_ms(self.rng, self.profile.typing_wpm),
                    )
                    if is_typo:
                        await self.page.wait_for_timeout(
                            self.rng.uniform(80, 220)
                        )
                        await self.page.keyboard.press("Backspace")
                # space between words
                await self.page.keyboard.type(
                    " ", delay=type_delay_ms(self.rng, self.profile.typing_wpm)
                )
                if self.rng.random() < 0.12:
                    await self.page.wait_for_timeout(
                        self.rng.uniform(220, 650)
                    )
            return True
        except Exception as e:
            log.debug("type_into failed selector=%s err=%r", selector, e)
            return False

    # --- hover-a-random-thing ---------------------------------------------

    async def hover_random_element(self, selectors: list[str]) -> bool:
        """Hover a random matching link/item — adds mouse-noise, not a click."""
        if self.is_mobile:
            return False
        for sel in self.rng.sample(selectors, len(selectors)):
            try:
                handles = await self.page.query_selector_all(sel)
            except Exception:
                continue
            if not handles:
                continue
            handle = self.rng.choice(handles)
            box = await handle.bounding_box()
            if not box:
                continue
            cx = box["x"] + box["width"] / 2.0
            cy = box["y"] + box["height"] / 2.0
            if cy < 0 or cy > (self.page.viewport_size or {}).get(
                "height", 10_000
            ):
                continue
            await self.move_to(cx, cy, target_w=box["width"])
            await self.page.wait_for_timeout(self.rng.uniform(220, 900))
            return True
        return False

    # --- tab close ---------------------------------------------------------

    async def close_tab_like_human(self) -> None:
        """Random short pause then close the page. Browser context stays open
        so the Controller's `storage_state` snapshot can still read cookies."""
        await self.page.wait_for_timeout(self.rng.uniform(300, 1200))
        try:
            await self.page.close(run_before_unload=True)
        except Exception:
            try:
                await self.page.close()
            except Exception:
                pass
