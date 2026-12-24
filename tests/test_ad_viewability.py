"""Regression: ad viewability linger should pause when ads are
visible in viewport, and no-op cleanly otherwise."""
from __future__ import annotations

import random
import asyncio

from ghosttraffic.behavior.ad_viewability import (
    _AD_SELECTORS, linger_on_visible_ads,
)


def test_known_selectors_cover_adsterra_and_adsense():
    """The selectors must include patterns for the ad networks we
    target — otherwise viewability will miss them."""
    sel = ",".join(_AD_SELECTORS)
    assert "adsterra" in sel
    assert "adsbygoogle" in sel
    assert "doubleclick" in sel


def test_linger_returns_zero_on_page_without_ads():
    """Mock page that returns no ad elements — should return 0 and
    not sleep."""
    class FakePage:
        viewport_size = {"width": 1920, "height": 1080}
        slept_ms = 0
        async def query_selector_all(self, sel):
            return []
        async def wait_for_timeout(self, ms):
            self.slept_ms += ms
    p = FakePage()
    r = asyncio.run(linger_on_visible_ads(p, rng=random.Random(1)))
    assert r == 0
    assert p.slept_ms == 0


def test_linger_sleeps_when_ad_visible():
    """One visible ad in viewport → lingers 1-3s."""
    class FakeHandle:
        async def bounding_box(self):
            return {"x": 100, "y": 200, "width": 300, "height": 250}
    class FakePage:
        viewport_size = {"width": 1920, "height": 1080}
        slept_ms = 0
        async def query_selector_all(self, sel):
            return [FakeHandle()]
        async def wait_for_timeout(self, ms):
            self.slept_ms += ms
    p = FakePage()
    r = asyncio.run(linger_on_visible_ads(p, rng=random.Random(1)))
    assert r == 1
    assert 1000 <= p.slept_ms <= 3000, p.slept_ms


def test_linger_ignores_offscreen_ads():
    """Ad box above viewport (negative y) → not counted."""
    class FakeHandle:
        async def bounding_box(self):
            return {"x": 0, "y": -500, "width": 100, "height": 100}
    class FakePage:
        viewport_size = {"width": 1920, "height": 1080}
        slept_ms = 0
        async def query_selector_all(self, sel):
            return [FakeHandle()]
        async def wait_for_timeout(self, ms):
            self.slept_ms += ms
    p = FakePage()
    r = asyncio.run(linger_on_visible_ads(p, rng=random.Random(1)))
    assert r == 0
    assert p.slept_ms == 0
