from __future__ import annotations

import random

from ghosttraffic.profiles.dataset_inapp import (
    INAPP_PATTERNS, available_sources, inapp_ua_for,
)


def test_available_sources_keys_match_patterns():
    # Every source in `available_sources` must have at least one
    # ios or android pattern available.
    for src in available_sources():
        has_ios = f"{src}_ios" in INAPP_PATTERNS and INAPP_PATTERNS[f"{src}_ios"]
        has_and = f"{src}_android" in INAPP_PATTERNS and INAPP_PATTERNS[f"{src}_android"]
        assert has_ios or has_and, f"no pattern for {src}"


def test_facebook_ios_ua_shape():
    ua = inapp_ua_for("facebook", "iOS", rng=random.Random(0))
    assert ua and "FBAN" in ua and "FBAV" in ua
    assert "iPhone" in ua


def test_instagram_android_ua_shape():
    ua = inapp_ua_for("instagram", "android", rng=random.Random(0))
    assert ua and "Instagram" in ua and "Mobile Safari" in ua


def test_tiktok_ios_mentions_musical():
    ua = inapp_ua_for("tiktok", "iOS", rng=random.Random(0))
    assert ua and "musical_ly" in ua


def test_unknown_source_returns_none():
    assert inapp_ua_for("direct", "iOS", rng=random.Random(0)) is None
    assert inapp_ua_for("google", "android", rng=random.Random(0)) is None
