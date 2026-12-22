"""Tests for post_click landing behavior."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from ghosttraffic.behavior.post_click import simulate_landing_behavior


def _actor_page(viewport=(1280, 720)):
    page = MagicMock()
    page.viewport_size = {"width": viewport[0], "height": viewport[1]}
    page.wait_for_timeout = AsyncMock()
    page.evaluate = AsyncMock(return_value=0)      # no CTA elements found
    page.evaluate_handle = AsyncMock(return_value=MagicMock(
        as_element=lambda: None))
    page.on = MagicMock()
    actor = MagicMock()
    actor.page = page
    actor.scroll = AsyncMock()
    actor.move_to = AsyncMock()
    return actor


def test_disabled_returns_skipped(monkeypatch):
    monkeypatch.setenv("GT_POST_CLICK_SIM", "0")
    actor = _actor_page()

    async def _run():
        return await simulate_landing_behavior(actor)

    r = asyncio.run(_run())
    assert r == {"skipped": True}


def test_basic_landing_scrolls_and_dwells(monkeypatch):
    monkeypatch.setenv("GT_POST_CLICK_SIM", "1")
    actor = _actor_page()

    async def _run():
        return await simulate_landing_behavior(
            actor, min_dwell_s=0.1, max_dwell_s=0.2)

    r = asyncio.run(_run())
    assert r["skipped"] is False
    assert r["scrolled"] >= 0
    assert r["cta_clicked"] is False  # no CTA elements → not clicked


def test_no_cta_elements_doesnt_crash(monkeypatch):
    """Page with no buttons matching CTA patterns → finishes cleanly."""
    monkeypatch.setenv("GT_POST_CLICK_SIM", "1")
    actor = _actor_page()
    actor.page.evaluate = AsyncMock(return_value=0)

    async def _run():
        return await simulate_landing_behavior(
            actor, min_dwell_s=0.1, max_dwell_s=0.2)

    r = asyncio.run(_run())
    assert r["hovered"] == 0


def test_scroll_crash_doesnt_abort(monkeypatch):
    monkeypatch.setenv("GT_POST_CLICK_SIM", "1")
    actor = _actor_page()
    actor.scroll = AsyncMock(side_effect=Exception("page detached"))

    async def _run():
        return await simulate_landing_behavior(
            actor, min_dwell_s=0.1, max_dwell_s=0.15)

    r = asyncio.run(_run())
    assert r["skipped"] is False


def test_click_cancel_prob_env_bounds(monkeypatch):
    from ghosttraffic.behavior.post_click import _click_cancel_prob
    monkeypatch.setenv("GT_CTA_CLICK_PROB", "0.25")
    assert _click_cancel_prob() == 0.25
    monkeypatch.setenv("GT_CTA_CLICK_PROB", "not-a-number")
    assert _click_cancel_prob() == 0.10
