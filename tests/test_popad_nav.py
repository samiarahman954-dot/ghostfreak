"""Tests for the popad double-click navigation helper."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest


def _actor(page):
    a = MagicMock()
    a.page = page
    return a


def _page(url_now, url_after_click, popups=()):
    p = MagicMock()
    p.url = url_now
    p.wait_for_timeout = AsyncMock()
    p.goto = AsyncMock()
    ctx = MagicMock()
    popup_iter = iter(popups)

    async def _wait_for_event(name, timeout=0):
        try:
            return next(popup_iter)
        except StopIteration:
            raise asyncio.TimeoutError()
    ctx.wait_for_event = _wait_for_event
    p.context = ctx

    # URL only "changes" after the second click sequence completes.
    call_count = {"n": 0}

    async def _click(*a, **k):
        call_count["n"] += 1
        if call_count["n"] >= 2:
            p.url = url_after_click
    return p, _click, call_count


def test_popad_second_click_navigates():
    """First click fires popad, second click navigates."""
    from ghosttraffic.behavior.popad_nav import click_through_popad
    page, click_fn, _ = _page("https://site.com/",
                               "https://site.com/article", popups=(None,))
    el = MagicMock()
    el.click = AsyncMock(side_effect=click_fn)
    actor = _actor(page)
    ok = asyncio.run(click_through_popad(actor, el,
                                          href_fallback="https://site.com/article"))
    assert ok is True
    assert el.click.await_count == 2


def test_popad_fallback_goto_when_both_clicks_do_nothing():
    """If neither click navigates, fall back to page.goto."""
    from ghosttraffic.behavior.popad_nav import click_through_popad
    page, _, _ = _page("https://site.com/", "https://site.com/other")
    page.url = "https://site.com/"   # stays stuck
    el = MagicMock()
    el.click = AsyncMock()
    # After goto, make URL change:
    async def _goto(url, **k):
        page.url = url
    page.goto = AsyncMock(side_effect=_goto)
    ok = asyncio.run(click_through_popad(_actor(page), el,
                                          href_fallback="https://site.com/other"))
    assert ok is True
    page.goto.assert_awaited()


def test_popad_no_fallback_href_returns_false():
    """Without a fallback href, neither-click-worked returns False."""
    from ghosttraffic.behavior.popad_nav import click_through_popad
    page, _, _ = _page("https://site.com/", "https://site.com/other")
    page.url = "https://site.com/"
    el = MagicMock()
    el.click = AsyncMock()
    ok = asyncio.run(click_through_popad(_actor(page), el))
    assert ok is False


def test_popad_direct_nav_returns_true_after_one_click():
    """Sites without popad: first click navigates straight away."""
    from ghosttraffic.behavior.popad_nav import click_through_popad
    page = MagicMock()
    page.url = "https://site.com/"
    page.wait_for_timeout = AsyncMock()
    page.goto = AsyncMock()
    ctx = MagicMock()
    async def _wait(_, timeout=0): raise asyncio.TimeoutError()
    ctx.wait_for_event = _wait
    page.context = ctx
    el = MagicMock()
    async def _click(**_):
        page.url = "https://site.com/article"
    el.click = AsyncMock(side_effect=_click)
    ok = asyncio.run(click_through_popad(_actor(page), el,
                                          href_fallback="https://x"))
    assert ok is True
    assert el.click.await_count == 1
