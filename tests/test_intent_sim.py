"""Tests for intent_sim (multi-page + shopping intent)."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from ghosttraffic.behavior.intent_sim import (
    collect_internal_links, browse_additional_pages,
    simulate_shopping_intent,
)


def _page(url="https://example.com/", hrefs=None, viewport=(1280, 720),
          selector_results=None):
    p = MagicMock()
    p.url = url
    responses = []
    responses.append(hrefs or [])  # first evaluate() → collect_internal_links
    p.evaluate = AsyncMock(side_effect=responses)
    p.goto = AsyncMock()
    p.wait_for_timeout = AsyncMock()
    p.viewport_size = {"width": viewport[0], "height": viewport[1]}
    p.query_selector = AsyncMock(
        side_effect=selector_results or [None] * 12)
    return p


def _actor(page):
    a = MagicMock()
    a.page = page
    a.scroll = AsyncMock()
    a.move_to = AsyncMock()
    return a


# ─── internal link collection ───────────────────────────────────────
def test_collect_internal_links_filters_cross_host():
    p = _page(hrefs=[
        "https://example.com/a",
        "https://other.com/x",
        "https://example.com/b",
    ])
    a = _actor(p)

    async def _run():
        return await collect_internal_links(a, current_host="example.com")

    out = asyncio.run(_run())
    assert out == ["https://example.com/a", "https://example.com/b"]


def test_collect_internal_links_filters_bad_paths():
    p = _page(hrefs=[
        "https://example.com/",
        "https://example.com/wp-login.php",
        "https://example.com/cart",
        "https://example.com/about",
    ])
    a = _actor(p)

    async def _run():
        return await collect_internal_links(a, current_host="example.com")

    out = asyncio.run(_run())
    assert "https://example.com/" in out
    assert "https://example.com/about" in out
    assert all("wp-login" not in u for u in out)
    assert all("/cart" not in u for u in out)


def test_collect_internal_links_handles_eval_error():
    p = MagicMock()
    p.evaluate = AsyncMock(side_effect=Exception("page died"))
    a = _actor(p)

    async def _run():
        return await collect_internal_links(a, current_host="example.com")

    assert asyncio.run(_run()) == []


# ─── multi-page browsing ──────────────────────────────────────────────
def test_browse_additional_pages_respects_disable(monkeypatch):
    monkeypatch.setenv("GT_MULTI_PAGE", "0")
    p = _page(hrefs=["https://example.com/a"])
    a = _actor(p)

    async def _run():
        return await browse_additional_pages(a)

    assert asyncio.run(_run()) == 0


def test_browse_additional_pages_visits_links(monkeypatch):
    monkeypatch.setenv("GT_MULTI_PAGE", "1")
    p = _page(url="https://example.com/",
              hrefs=["https://example.com/a",
                     "https://example.com/b",
                     "https://example.com/c"])
    # 2nd and 3rd calls to evaluate() happen in subsequent loops —
    # return the same list each time so fresh links exist
    p.evaluate = AsyncMock(side_effect=[
        ["https://example.com/a", "https://example.com/b"],
        ["https://example.com/a", "https://example.com/b"],
        ["https://example.com/a", "https://example.com/b"],
    ])
    a = _actor(p)

    async def _run():
        return await browse_additional_pages(
            a, pages_min=2, pages_max=2,
            dwell_min_s=0.01, dwell_max_s=0.02)

    visited = asyncio.run(_run())
    assert visited == 2
    assert p.goto.await_count == 2


def test_browse_additional_pages_handles_no_links():
    p = _page(hrefs=[])
    a = _actor(p)

    async def _run():
        return await browse_additional_pages(a)

    assert asyncio.run(_run()) == 0
    p.goto.assert_not_called()


def test_browse_additional_pages_handles_goto_failure(monkeypatch):
    monkeypatch.setenv("GT_MULTI_PAGE", "1")
    p = _page(url="https://example.com/",
              hrefs=["https://example.com/a"])
    p.evaluate = AsyncMock(side_effect=[
        ["https://example.com/a"],
        ["https://example.com/a"],
    ])
    p.goto = AsyncMock(side_effect=Exception("navigation timeout"))
    a = _actor(p)

    async def _run():
        return await browse_additional_pages(
            a, pages_min=1, pages_max=1,
            dwell_min_s=0.01, dwell_max_s=0.02)

    # Doesn't crash, returns 0 visited
    assert asyncio.run(_run()) == 0


# ─── shopping intent ─────────────────────────────────────────────────
def test_simulate_shopping_intent_disabled(monkeypatch):
    monkeypatch.setenv("GT_INTENT_SIM", "0")
    p = MagicMock()
    a = _actor(p)

    async def _run():
        return await simulate_shopping_intent(a)

    assert asyncio.run(_run()) is False


def test_simulate_shopping_intent_no_matching_selectors(monkeypatch):
    """When page has none of our target selectors, returns False without
    crashing."""
    monkeypatch.setenv("GT_INTENT_SIM", "1")
    p = MagicMock()
    p.evaluate = AsyncMock()
    p.wait_for_timeout = AsyncMock()
    p.viewport_size = {"width": 1280, "height": 720}
    p.query_selector = AsyncMock(return_value=None)
    a = _actor(p)

    async def _run():
        return await simulate_shopping_intent(a)

    assert asyncio.run(_run()) is False


def test_simulate_shopping_intent_hovers_products(monkeypatch):
    monkeypatch.setenv("GT_INTENT_SIM", "1")
    p = MagicMock()
    p.evaluate = AsyncMock()
    p.wait_for_timeout = AsyncMock()
    p.viewport_size = {"width": 1280, "height": 720}

    # First few selectors return a usable element, rest return None.
    good_el = MagicMock()
    good_el.bounding_box = AsyncMock(return_value={
        "x": 100, "y": 100, "width": 200, "height": 50})
    # Enough elements so at least hovered >= 3 triggers (hits break)
    p.query_selector = AsyncMock(side_effect=(
        [good_el, good_el, good_el, good_el] + [None] * 5))
    a = _actor(p)

    async def _run():
        return await simulate_shopping_intent(a)

    assert asyncio.run(_run()) is True
    assert a.move_to.await_count >= 1
