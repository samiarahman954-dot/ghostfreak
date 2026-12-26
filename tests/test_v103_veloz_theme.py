"""v0.12.103 — ad monitor for chef's Veloz WordPress theme.

Chef's ads live INSIDE <iframe srcdoc> created by Veloz's main.js
fill() function. Generic container selectors miss them completely.
Added Veloz-specific selectors + srcdoc iframe content inspection.
"""
import asyncio
import pathlib
import sys
sys.path.insert(0, "src")


def test_summary_includes_veloz_fields():
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _P:
        def on(self, event, fn): pass
        async def wait_for_timeout(self, ms): pass
        async def evaluate(self, *a, **k):
            return {
                "containers": [],
                "hasAds": 0,
                "adScripts": 0,
                "pageUrl": "https://cyberanowar.xyz/",
                "velozSlots": 5,
                "velozFilled": 3,
                "velozPending": 2,
                "srcdocIframes": 3,
                "srcdocWithAds": 3,
            }

    m = AdRenderMonitor()
    r = asyncio.run(m.summarize_and_log(_P()))
    assert r["veloz_slots"] == 5
    assert r["veloz_filled"] == 3
    assert r["veloz_pending"] == 2
    assert r["srcdoc_iframes"] == 3
    assert r["srcdoc_with_ads"] == 3


def test_verdict_rendered_when_veloz_filled():
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _P:
        def on(self, event, fn): pass
        async def wait_for_timeout(self, ms): pass
        async def evaluate(self, *a, **k):
            return {
                "containers": [],
                "hasAds": 0,
                "adScripts": 1,
                "pageUrl": "https://x/",
                "velozSlots": 5,
                "velozFilled": 3,
                "velozPending": 2,
                "srcdocIframes": 3,
                "srcdocWithAds": 3,
            }

    m = AdRenderMonitor()
    m.ad_requests = [{"url": "https://bauval.org/x"}]
    r = asyncio.run(m.summarize_and_log(_P()))
    assert r["verdict"] == "rendered"


def test_verdict_intersection_not_triggered():
    """Chef's situation: 5 slots on page but 0 srcdoc iframes created
    = the IntersectionObserver never fired (slots too far below
    viewport, dwell too short)."""
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _P:
        def on(self, event, fn): pass
        async def wait_for_timeout(self, ms): pass
        async def evaluate(self, *a, **k):
            return {
                "containers": [],
                "hasAds": 0,
                "adScripts": 0,
                "pageUrl": "https://x/",
                "velozSlots": 5,
                "velozFilled": 0,
                "velozPending": 5,
                "srcdocIframes": 0,
                "srcdocWithAds": 0,
            }

    m = AdRenderMonitor()
    r = asyncio.run(m.summarize_and_log(_P()))
    assert r["verdict"] == "intersection_not_triggered"


def test_verdict_requested_but_empty_with_srcdoc():
    """Veloz created srcdoc iframes but ad server returned no-fill."""
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _P:
        def on(self, event, fn): pass
        async def wait_for_timeout(self, ms): pass
        async def evaluate(self, *a, **k):
            return {
                "containers": [],
                "hasAds": 0,
                "adScripts": 0,
                "pageUrl": "https://x/",
                "velozSlots": 5,
                "velozFilled": 0,
                "velozPending": 0,
                "srcdocIframes": 5,
                "srcdocWithAds": 0,
            }

    m = AdRenderMonitor()
    m.ad_requests = [{"url": "https://bauval.org/x"}]
    r = asyncio.run(m.summarize_and_log(_P()))
    assert r["verdict"] == "requested_but_empty"


def test_strict_selectors_include_veloz():
    body = pathlib.Path("src/ghosttraffic/behavior/ad_render_monitor.py").read_text()
    assert ".slot[data-slot]" in body
    assert "slot-" in body


def test_dwell_selectors_include_veloz_slots():
    """dwell_on_ads needs to scroll to .slot elements to trigger the
    800px IntersectionObserver in Veloz."""
    from ghosttraffic.behavior.ad_viewability import _AD_SELECTORS
    joined = ",".join(_AD_SELECTORS)
    assert ".slot[data-slot]" in joined, (
        "dwell_on_ads must scroll to Veloz .slot elements")


def test_srcdoc_iframe_detection_logic():
    """The JS must read iframe.srcdoc + enter contentDocument to
    detect if ad rendered inside."""
    body = pathlib.Path("src/ghosttraffic/behavior/ad_render_monitor.py").read_text()
    assert "f.srcdoc" in body
    assert "contentDocument" in body
    assert "innerHTML" in body
