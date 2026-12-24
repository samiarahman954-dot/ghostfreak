"""Regression: planner must honour session persona per build_plan.

Without this, every plan uses identical dwell bounds and click rate —
fixed pattern that behavioral detectors spot."""
from __future__ import annotations

import random
from collections import Counter

from ghosttraffic.journeys.planner import build_plan
from ghosttraffic.campaigns.schema import Campaign


def _dummy_profile():
    import uuid
    from types import SimpleNamespace
    return SimpleNamespace(
        id=uuid.uuid4(),
        geo_country="US", device_type=SimpleNamespace(value="desktop"),
        search_keywords=["cyber"],
    )


def _dummy_campaign():
    return Campaign(
        id="t", name="t",
        target_url="https://example.com/",
        target_hostname="example.com",
        target_keywords=["cybersecurity"],
        dwell_seconds_min=10.0,  # wide bounds so persona's inner range wins
        dwell_seconds_max=1000.0,
        smartlink_click_probability=1.0,  # always click so persona decides
    )


def test_dwell_bounds_vary_across_plans():
    """Many plans → observed dwell ranges should NOT be identical."""
    camp = _dummy_campaign()
    prof = _dummy_profile()
    bounds_seen = set()
    for i in range(200):
        rng = random.Random(i)
        plan = build_plan(camp, prof, rng=rng)
        target_step = next(s for s in plan.steps if s.label == "target_dwell")
        pay = target_step.payload
        bounds_seen.add((pay["min_seconds"], pay["max_seconds"]))
    # At least 3 distinct bounds across 200 plans (from 4 personas).
    assert len(bounds_seen) >= 3, bounds_seen


def test_personas_appear_in_proportion():
    """Over many plans, persona labels follow the expected distribution."""
    camp = _dummy_campaign()
    prof = _dummy_profile()
    counts = Counter()
    for i in range(2000):
        rng = random.Random(i)
        plan = build_plan(camp, prof, rng=rng)
        target = next(s for s in plan.steps if s.label == "target_dwell")
        counts[target.payload.get("persona")] += 1
    # All 4 personas should appear at least once.
    assert set(counts.keys()) == {"normal", "skim", "deep_read", "quick_bounce"}
    # Normal should dominate (~60%).
    assert counts["normal"] > counts["skim"]
    assert counts["normal"] > counts["deep_read"]
