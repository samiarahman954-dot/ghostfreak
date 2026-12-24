"""Regression: block-page detector catches Reddit/Cloudflare/
DataDome challenge pages so we don't dwell 90-300s on a dead page."""
from __future__ import annotations

import asyncio

from ghosttraffic.behavior.block_detector import (
    _BLOCK_BODY_PATTERNS, _BLOCK_TITLES, _BLOCK_URL_FRAGMENTS,
    detect_block, is_block_reason,
)


def test_signatures_cover_reddit_and_cloudflare():
    bodies = ",".join(_BLOCK_BODY_PATTERNS).lower()
    assert "network security" in bodies
    assert "cf-challenge" in bodies
    assert "datadome" in bodies
    urls = ",".join(_BLOCK_URL_FRAGMENTS)
    assert "/?solution=" in urls   # Reddit
    assert "cdn-cgi/challenge-platform" in urls  # Cloudflare
    titles = ",".join(_BLOCK_TITLES)
    assert "blocked by" in titles
    assert "just a moment" in titles


class _FakePage:
    def __init__(self, *, url="https://x.com/", title="OK",
                 body="<html>fine</html>"):
        self.url = url
        self._title = title
        self._body = body
    async def title(self):
        return self._title
    async def content(self):
        return self._body


def test_reddit_url_fragment_detected():
    page = _FakePage(
        url="https://reddit.com/?solution=0857a7f4&js_challenge=1",
        title="reddit.com", body="<html>loading</html>",
    )
    reason = asyncio.run(detect_block(page))
    assert reason and reason.startswith("url:"), reason


def test_block_title_detected():
    page = _FakePage(
        url="https://example.com/",
        title="Attention Required! | Cloudflare",
        body="<html>...</html>",
    )
    reason = asyncio.run(detect_block(page))
    assert reason and "attention required" in reason


def test_block_body_detected():
    page = _FakePage(
        url="https://example.com/",
        title="Site",
        body="<html>you've been blocked by network security</html>",
    )
    reason = asyncio.run(detect_block(page))
    # One of the body patterns should match (first hit wins).
    assert reason and reason.startswith("body:"), reason


def test_clean_page_returns_none():
    page = _FakePage(
        url="https://cyberanowar.xyz/",
        title="Cybersecurity blog",
        body="<html>welcome to our cybersecurity guide</html>",
    )
    reason = asyncio.run(detect_block(page))
    assert reason is None, reason


def test_is_block_reason_helper():
    assert is_block_reason("url:/?solution=") is True
    assert is_block_reason(None) is False
    assert is_block_reason("") is False


def test_reddit_weight_dropped():
    """Default Reddit weight must be <=1.0 — higher = chef hits
    "network security" pages too often."""
    from ghosttraffic.journeys.registry import SOURCES
    assert SOURCES["reddit"].default_weight <= 1.0, (
        f"Reddit weight too high: {SOURCES['reddit'].default_weight}"
    )
