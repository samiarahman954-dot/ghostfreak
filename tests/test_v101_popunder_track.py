"""v0.12.101 — ad monitor must track popunder/new-tab pages too.

Deep audit found: Adsterra popunder opens new tab, but our monitor
only tracked the main page. Added context.on('page') hook so any new
page auto-attaches the same listeners.
"""
import asyncio
import sys
sys.path.insert(0, "src")


def test_attach_hooks_context_for_popunders():
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _Context:
        def __init__(self):
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    class _Page:
        def __init__(self, ctx):
            self.context = ctx
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    ctx = _Context()
    page = _Page(ctx)
    m = AdRenderMonitor()
    m.attach(page)

    # Verify the page got all 4 handlers
    for e in ("request", "response", "requestfailed", "console"):
        assert e in page._listeners, f"main page missing {e} handler"

    # Verify context got the popunder hook
    assert "page" in ctx._listeners, "context popunder hook missing"


def test_popunder_new_tab_gets_wired():
    """Simulate context opening a new tab — its handlers should be
    attached automatically."""
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _Context:
        def __init__(self):
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    class _Page:
        def __init__(self, ctx):
            self.context = ctx
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    ctx = _Context()
    main_page = _Page(ctx)
    m = AdRenderMonitor()
    m.attach(main_page)

    # Simulate a popunder opening
    new_page = _Page(ctx)
    ctx._listeners["page"](new_page)

    # The new page should have all 4 handlers wired
    for e in ("request", "response", "requestfailed", "console"):
        assert e in new_page._listeners, f"new tab missing {e} handler"


def test_popunder_requests_recorded_in_same_monitor():
    """Requests from popunder page should accumulate into the same
    monitor so the verdict covers all ad traffic across tabs."""
    from ghosttraffic.behavior.ad_render_monitor import AdRenderMonitor

    class _FakeReq:
        def __init__(self, url):
            self.url = url
            self.method = "GET"
            self.resource_type = "script"

    class _Context:
        def __init__(self):
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    class _Page:
        def __init__(self, ctx):
            self.context = ctx
            self._listeners = {}
        def on(self, event, fn):
            self._listeners[event] = fn

    ctx = _Context()
    main = _Page(ctx)
    m = AdRenderMonitor()
    m.attach(main)

    # main-page ad request
    main._listeners["request"](_FakeReq("https://bauval.org/21/x"))
    assert len(m.ad_requests) == 1

    # popunder opens → another ad request on that page
    pop = _Page(ctx)
    ctx._listeners["page"](pop)
    pop._listeners["request"](_FakeReq("https://abscloud.org/1/y"))

    assert len(m.ad_requests) == 2, \
        "popunder ad request not recorded in monitor"
