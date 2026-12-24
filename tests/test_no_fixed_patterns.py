"""Regression: no fixed patterns anywhere — chef's rule.

Verifies variability across:
  1. Block detector patterns don't match generic consent-page HTML
  2. Entry fallback picks randomly from a shuffled pool
  3. Burst timing has sub-session jitter (not metronome)
  4. Entry weight sampling has per-pick jitter
  5. Direct weight dropped so it's rarely picked
"""
from __future__ import annotations

import asyncio
import inspect
import random
import time
import statistics


# ---- 1. Block detector: no false positive on Google consent --------

def test_block_detector_no_false_positive_on_consent():
    from ghosttraffic.behavior.block_detector import detect_block

    class FakePage:
        def __init__(self, url, title, body):
            self.url = url; self._title = title; self._body = body
        async def title(self): return self._title
        async def content(self): return self._body

    # Simulate Google cookie-consent page (should NOT trigger block)
    page = FakePage(
        url="https://www.google.com/?hl=en-US",
        title="Google",
        body='<html><body><div class="consent-form">'
             '<form><button>Accept all</button>'
             '<button>Reject all</button></form></div></body></html>',
    )
    reason = asyncio.run(detect_block(page))
    assert reason is None, (
        f"Google consent page falsely flagged as block: {reason}"
    )


def test_block_detector_still_catches_real_blocks():
    from ghosttraffic.behavior.block_detector import detect_block

    class FakePage:
        def __init__(self, url, title, body):
            self.url = url; self._title = title; self._body = body
        async def title(self): return self._title
        async def content(self): return self._body

    # Reddit block URL
    p1 = FakePage("https://reddit.com/?solution=abc&jsc_challenge=1",
                  "Reddit", "...")
    assert asyncio.run(detect_block(p1)) is not None

    # Cloudflare challenge HTML
    p2 = FakePage("https://example.com/",
                  "Just a moment...",
                  '<html><script>window.__cf_chl_opt={}</script></html>')
    assert asyncio.run(detect_block(p2)) is not None


# ---- 2. Entry fallback source has random retry pool ----------------

def test_entry_fallback_uses_random_retry():
    from ghosttraffic.journeys import runner
    src = inspect.getsource(runner)
    # Must shuffle a pool before trying alternates
    assert "retry_pool" in src, "runner must have random retry pool"
    assert "shuffle(retry_pool)" in src, (
        "retry_pool must be shuffled (random order, not fixed chain)"
    )
    assert "retry_pool[:2]" in src, (
        "runner should try 2 random alternates before direct"
    )


# ---- 3. Burst timing has jitter ------------------------------------

def test_burst_timing_has_random_jitter():
    from ghosttraffic.scheduler.planner import commit_plan
    from ghosttraffic.campaigns.schema import Campaign
    from unittest.mock import MagicMock
    import uuid

    camp = Campaign(
        id=str(uuid.uuid4()), name="t", target_url="https://x.com/",
        target_hostname="x.com", keywords=["kw"],
        geo_allowlist=["US"], device_allowlist=["desktop"],
    )
    q = MagicMock()
    all_due = []
    q.enqueue_many = lambda jobs: (all_due.extend(j.due_epoch for j in jobs)
                                    or len(jobs))
    now = time.time()
    commit_plan(camp, target_sessions=10, queue=q, rng=random.Random(1))
    gaps = sorted([t - now for t in all_due])
    inter = [gaps[i+1] - gaps[i] for i in range(len(gaps)-1)]
    # Must NOT be evenly spaced — stdev of gaps should be nonzero.
    if len(inter) > 1:
        sd = statistics.pstdev(inter)
        assert sd > 10, (
            f"burst timing too regular — stdev of inter-gaps={sd:.1f}s "
            f"(expected random jitter)"
        )


# ---- 4. Entry weight sampling has per-pick jitter ------------------

def test_entry_weight_has_jitter():
    from ghosttraffic.journeys.registry import sample_entry
    # With tight override, repeated picks should NOT always pick the
    # same source — jitter should flip top choice sometimes.
    picks = []
    for seed in range(200):
        r = random.Random(seed)
        pick = sample_entry("US", "desktop", True,
                            override={"google": 10.0, "bing": 8.0},
                            rng=r)
        picks.append(pick)
    # Without jitter: google weight always wins (if weights far apart)
    # With jitter ±20%: bing wins some fraction of the time.
    bing_count = picks.count("bing")
    assert bing_count >= 20, (
        f"bing only picked {bing_count}/200 — jitter too narrow"
    )


# ---- 5. Direct weight low in registry ------------------------------

def test_direct_weight_dropped_to_1_or_less():
    from ghosttraffic.journeys.registry import SOURCES
    assert SOURCES["direct"].default_weight <= 1.5, (
        f"direct weight too high: {SOURCES['direct'].default_weight}"
    )
