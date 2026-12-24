"""Regression: warmup and ref_hop steps come BEFORE entry, never
after. Post-entry warmup abandoned the target mid-visit, which chef
saw as "target → source → target" flashing and detectors read as
unnatural behavior."""
import inspect

import ghosttraffic.journeys.planner as planner


def test_warmup_block_is_before_entry_in_source():
    src = inspect.getsource(planner)
    # The warmup block must appear before the entry step append.
    warmup_idx = src.find('"warmup:')
    entry_idx = src.find('kind=StepKind.entry, label=f"entry:{entry}"')
    assert warmup_idx != -1, "warmup label not found"
    assert entry_idx != -1, "entry step not found"
    assert warmup_idx < entry_idx, (
        f"warmup block (index {warmup_idx}) must precede entry "
        f"(index {entry_idx}) — post-entry warmup abandons target"
    )


def test_ref_hop_block_is_before_entry():
    src = inspect.getsource(planner)
    ref_idx = src.find('f"ref_hop_{i}"')
    entry_idx = src.find('kind=StepKind.entry, label=f"entry:{entry}"')
    assert ref_idx != -1 and entry_idx != -1
    assert ref_idx < entry_idx, "ref_hop block must precede entry"


def test_built_plan_order():
    """Build a real plan and check step kinds: no warmup comes after
    the entry step in the generated sequence."""
    from ghosttraffic.journeys.planner import build_plan
    from ghosttraffic.campaigns.schema import Campaign
    from types import SimpleNamespace
    import uuid, random

    camp = Campaign(
        id=str(uuid.uuid4()), name="t", target_url="https://x.com/",
        target_hostname="x.com", keywords=["kw"],
        warmup_enabled=True, warmup_sites_min=1, warmup_sites_max=2,
        referrer_chain_depth=2,
    )
    from ghosttraffic.db.models import DeviceType
    prof = SimpleNamespace(
        id=uuid.uuid4(), geo_country="US", geo_city="New York",
        device_type=DeviceType.desktop, languages=["en"],
        preferred_sites=[], timezone="America/New_York",
        chronotype="balanced", search_keywords=[], os_family="windows",
        active_hours=list(range(24)),
    )
    plan = build_plan(camp, prof, rng=random.Random(42))
    kinds = [s.kind.value for s in plan.steps]
    entry_pos = next(i for i, k in enumerate(kinds) if k == "entry")
    after_entry = kinds[entry_pos + 1:]
    assert "warmup" not in after_entry, (
        f"warmup found after entry step: {kinds}"
    )
