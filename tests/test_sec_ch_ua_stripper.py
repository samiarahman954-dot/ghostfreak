"""Regression: Safari/iOS/Firefox profiles must not leak Chromium
Sec-CH-UA brand headers."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from ghosttraffic.browser.sec_ch_ua_stripper import (
    _STRIP, should_strip,
)


def _profile(browser: str):
    return SimpleNamespace(browser=SimpleNamespace(value=browser))


def test_safari_stripped():
    assert should_strip(_profile("safari"))
    assert should_strip(_profile("safari_ios"))
    assert should_strip(_profile("firefox"))


def test_chrome_not_stripped():
    assert not should_strip(_profile("chrome"))
    assert not should_strip(_profile("chrome_android"))
    assert not should_strip(_profile("edge"))
    assert not should_strip(_profile("samsung"))


def test_strip_set_covers_all_sec_ch_ua_variants():
    """All known Sec-CH-UA headers that Chromium can emit."""
    required = {
        "sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform",
        "sec-ch-ua-platform-version", "sec-ch-ua-full-version",
        "sec-ch-ua-full-version-list", "sec-ch-ua-arch",
        "sec-ch-ua-bitness", "sec-ch-ua-model",
    }
    assert required.issubset(_STRIP), required - _STRIP


@pytest.mark.asyncio
async def test_install_is_noop_for_chromium():
    """Install on a Chrome profile should not register any route."""
    calls = []

    class FakeCtx:
        async def route(self, pattern, handler):
            calls.append(pattern)

    from ghosttraffic.browser.sec_ch_ua_stripper import install
    await install(FakeCtx(), _profile("chrome"))
    assert calls == []  # chrome profile: no route installed


@pytest.mark.asyncio
async def test_install_registers_route_for_safari():
    """Install on Safari profile registers a strip handler."""
    calls = []

    class FakeCtx:
        async def route(self, pattern, handler):
            calls.append((pattern, handler))

    from ghosttraffic.browser.sec_ch_ua_stripper import install
    await install(FakeCtx(), _profile("safari_ios"))
    assert len(calls) == 1
    pattern, handler = calls[0]
    assert pattern == "**/*"
    assert callable(handler)


@pytest.mark.asyncio
async def test_route_handler_strips_sec_ch_ua():
    """The route handler must strip every sec-ch-ua variant."""
    continued = {}

    class FakeRoute:
        def __init__(self, headers):
            self.request = SimpleNamespace(headers=headers)

        async def continue_(self, headers=None):
            continued["headers"] = headers

    from ghosttraffic.browser.sec_ch_ua_stripper import install

    captured_handler = []

    class FakeCtx:
        async def route(self, pattern, handler):
            captured_handler.append(handler)

    await install(FakeCtx(), _profile("safari"))
    handler = captured_handler[0]

    route = FakeRoute({
        "sec-ch-ua": "chromium",
        "Sec-CH-UA-Mobile": "?0",
        "sec-ch-ua-platform": "iOS",
        "user-agent": "Safari/17",
        "accept": "*/*",
    })
    await handler(route)

    result = continued["headers"]
    assert "user-agent" in result
    assert "accept" in result
    assert not any(k.lower().startswith("sec-ch-ua") for k in result)
