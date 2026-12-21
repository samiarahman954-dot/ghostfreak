from __future__ import annotations

import random

import pytest

from ghosttraffic.journeys.registry import (
    SOURCES, eligible_for, sample_entry,
)
from ghosttraffic.journeys.entries import ENTRY_REGISTRY


def test_every_source_has_handler():
    for sid in SOURCES:
        if sid == "social":
            continue  # alias dispatch
        assert sid in ENTRY_REGISTRY, f"no handler for {sid}"


def test_geo_gate_russian_only_for_yandex():
    rus = eligible_for("RU", "mobile", has_keyword=True)
    usa = eligible_for("US", "mobile", has_keyword=True)
    assert "yandex" in rus
    assert "yandex" not in usa


def test_geo_gate_baidu_china():
    assert "baidu" in eligible_for("CN", "mobile", has_keyword=True)
    assert "baidu" not in eligible_for("US", "desktop", has_keyword=True)


def test_device_gate_instagram_mobile_only():
    assert "instagram" in eligible_for("US", "mobile", has_keyword=False)
    assert "instagram" not in eligible_for("US", "desktop", has_keyword=False)


def test_tiktok_discover_mobile_only():
    us_desk = eligible_for("US", "desktop", has_keyword=True)
    us_mob = eligible_for("US", "mobile", has_keyword=True)
    assert "tiktok" not in us_desk and "tiktok" in us_mob
    assert "google_discover" not in us_desk and "google_discover" in us_mob


def test_keyword_gate_drops_search_engines_when_no_keyword():
    without = eligible_for("US", "mobile", has_keyword=False)
    assert "google" not in without and "bing" not in without
    # Non-search sources survive
    assert "facebook" in without and "direct" in without


def test_sample_returns_eligible_source():
    rng = random.Random(42)
    for _ in range(200):
        pick = sample_entry("US", "desktop", has_keyword=True, rng=rng)
        spec = SOURCES[pick]
        assert "desktop" in spec.device_filter
        if spec.geo_allow is not None:
            assert "US" in spec.geo_allow


def test_sample_override_narrows():
    rng = random.Random(7)
    picks = [
        sample_entry("US", "mobile", has_keyword=True,
                     override={"instagram": 1.0, "tiktok": 1.0}, rng=rng)
        for _ in range(100)
    ]
    assert set(picks) <= {"instagram", "tiktok"}


def test_sample_override_with_ineligible_falls_back_to_defaults():
    # instagram is mobile-only; if override only has instagram and profile is
    # desktop, we fall back to default eligible set.
    rng = random.Random(11)
    pick = sample_entry("US", "desktop", has_keyword=True,
                        override={"instagram": 1.0}, rng=rng)
    assert pick != "instagram"


def test_sample_empty_override_is_fine():
    pick = sample_entry("US", "desktop", has_keyword=True,
                        override={}, rng=random.Random(1))
    assert pick in SOURCES


def test_distribution_roughly_follows_weights():
    rng = random.Random(123)
    # Sampling 2000 times with default weights — google should be >= 20%
    # share given its 28 default weight among ~20 eligible sources.
    picks = [sample_entry("US", "desktop", has_keyword=True, rng=rng)
             for _ in range(2000)]
    google_share = picks.count("google") / len(picks)
    assert google_share > 0.15, f"google got {google_share:.2%}, expected > 15%"
