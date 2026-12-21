from __future__ import annotations

import random

from ghosttraffic.journeys.referrer_chain import Hop, build_chain


def test_depth_zero_returns_empty():
    assert build_chain(0) == []


def test_depth_caps_at_three():
    chain = build_chain(99, rng=random.Random(0))
    assert len(chain) == 3


def test_depth_negative_clamped():
    assert build_chain(-5) == []


def test_each_hop_has_https_url_and_dwell_tuple():
    chain = build_chain(2, rng=random.Random(42))
    assert len(chain) == 2
    for h in chain:
        assert isinstance(h, Hop)
        assert h.url.startswith("https://")
        assert isinstance(h.dwell_ms, tuple) and len(h.dwell_ms) == 2
        assert h.dwell_ms[0] < h.dwell_ms[1]
