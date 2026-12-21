"""Regression tests for the deep-check bug sweep. Each test locks down a
specific defect that only triggers in the packaged runtime or on a malformed
URL; pure unit test, no network, no browser."""
from __future__ import annotations

import random

from ghosttraffic.journeys.entries._base import sample_click_rank


class _FakeLink:
    def __init__(self, href: str | None):
        self._href = href
    async def get_attribute(self, _name: str):
        return self._href
    async def scroll_into_view_if_needed(self, timeout=None):
        pass
    async def click(self):
        pass


class _FakePage:
    def __init__(self, hrefs: list[str | None]):
        self._links = [_FakeLink(h) for h in hrefs]
    async def query_selector_all(self, _sel: str):
        return self._links
    async def wait_for_timeout(self, _ms: int):
        pass


def test_sample_click_rank_bounds():
    rng = random.Random(0)
    for _ in range(500):
        r = sample_click_rank(rng)
        assert 0 <= r <= 8


def test_hostname_match_handles_malformed_hrefs(monkeypatch):
    """BUG M regression: `href and hostname in urlparse(href).hostname or ""`
    used to raise on hrefs like `javascript:void(0)` because `urlparse().hostname`
    is None. Confirm the fix tolerates that."""
    import asyncio
    from ghosttraffic.journeys.entries._base import click_first_matching_link

    page = _FakePage([
        None,                               # no href
        "javascript:void(0)",               # no hostname
        "mailto:a@b.co",                    # no hostname
        "https://example.com/offer?x=1",    # matches
        "https://other.com/foo",            # no match
    ])
    rng = random.Random(0)

    async def _run():
        return await click_first_matching_link(page, "a", "example.com", rng)

    ok = asyncio.run(_run())
    assert ok is True, "should click the example.com link, not raise"


def test_hostname_match_returns_false_on_empty_hostname():
    import asyncio
    from ghosttraffic.journeys.entries._base import click_first_matching_link

    page = _FakePage([])
    rng = random.Random(0)

    async def _run():
        return await click_first_matching_link(page, "a", "example.com", rng)

    assert asyncio.run(_run()) is False


def test_creepjs_imports_without_crash():
    """BUG L regression: creepjs.py used to import compose_init_script which
    doesn't exist. Importing the module must not even touch it (lazy import
    is inside score_profiles), so just confirm import works."""
    import importlib
    import ghosttraffic.stealth_native.creepjs as mod
    importlib.reload(mod)
    assert hasattr(mod, "score_profiles")
    assert hasattr(mod, "_extract_score")


def test_creepjs_has_correct_inner_imports():
    """The inner imports of score_profiles() reference real symbols."""
    import inspect
    from ghosttraffic.stealth_native import creepjs
    src = inspect.getsource(creepjs.score_profiles)
    assert "build_init_script" in src, "fix must reference real symbol"
    assert "compose_init_script" not in src, "old typo must not come back"
    assert "from ghosttraffic.browser.fingerprint import derive" in src, (
        "build_init_script needs a Fingerprint — derive() must be imported"
    )
