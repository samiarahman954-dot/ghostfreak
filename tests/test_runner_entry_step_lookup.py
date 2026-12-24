"""Regression: runner must find the entry step by kind, not assume
plan.steps[0] holds target_url. After v0.12.36 reorder, steps[0]
is a warmup step with no target_url key — direct access raised
KeyError('target_url') in target_dwell step."""
from __future__ import annotations

import inspect
from ghosttraffic.journeys.runner import JourneyRunner


def test_runner_has_entry_step_helper():
    src = inspect.getsource(JourneyRunner)
    assert "_entry_step" in src, (
        "JourneyRunner must have _entry_step helper to safely look "
        "up the entry step by kind"
    )


def test_runner_no_longer_uses_plan_steps_0():
    src = inspect.getsource(JourneyRunner)
    # Must NOT read plan.steps[0] anywhere — that assumption broke
    # when warmup moved before entry.
    assert "plan.steps[0]" not in src, (
        "runner must not read plan.steps[0] — use _entry_step() "
        "which safely finds the entry step"
    )


def test_entry_step_lookup_works_on_reordered_plan():
    """Build a plan with warmup before entry and verify _entry_step
    returns the entry step, not the warmup step."""
    from ghosttraffic.journeys.planner import build_plan
    from ghosttraffic.campaigns.schema import Campaign
    from ghosttraffic.db.models import DeviceType
    from types import SimpleNamespace
    import uuid, random

    camp = Campaign(
        id=str(uuid.uuid4()), name="t", target_url="https://x.com/",
        target_hostname="x.com", keywords=["kw"],
        warmup_enabled=True, warmup_sites_min=1, warmup_sites_max=1,
        referrer_chain_depth=1,
    )
    prof = SimpleNamespace(
        id=uuid.uuid4(), geo_country="US", geo_city="New York",
        device_type=DeviceType.desktop, languages=["en"],
        preferred_sites=[], timezone="America/New_York",
        chronotype="balanced", search_keywords=[], os_family="windows",
        active_hours=list(range(24)),
    )
    plan = build_plan(camp, prof, rng=random.Random(42))

    runner = JourneyRunner.__new__(JourneyRunner)  # skip __init__
    entry = runner._entry_step(plan)
    assert entry is not None, "entry step not found"
    assert "target_url" in entry.payload, (
        "entry step payload must contain target_url"
    )
    assert "target_hostname" in entry.payload, (
        "entry step payload must contain target_hostname"
    )
