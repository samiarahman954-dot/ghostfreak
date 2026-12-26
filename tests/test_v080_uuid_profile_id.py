"""v0.12.80 — regression: Profile.id is UUID, must not crash downstream."""
import uuid


def test_motor_baseline_accepts_uuid():
    """for_profile must not call .encode() on a UUID object directly."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    u = uuid.uuid4()
    mb1 = for_profile(u)
    assert mb1 is not None
    # Deterministic: same UUID → same baseline
    mb2 = for_profile(u)
    assert mb1.click_latency_mu_ms == mb2.click_latency_mu_ms


def test_motor_baseline_accepts_string():
    """Backwards-compat: string ids still work."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    mb1 = for_profile("abc-123")
    mb2 = for_profile("abc-123")
    assert mb1.click_latency_mu_ms == mb2.click_latency_mu_ms


def test_uuid_and_str_of_uuid_give_same_result():
    """UUID('...') and str(UUID('...')) must hash to the same baseline."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    u = uuid.uuid4()
    mb_uuid = for_profile(u)
    mb_str = for_profile(str(u))
    assert mb_uuid.click_latency_mu_ms == mb_str.click_latency_mu_ms
    assert mb_uuid.key_dwell_mu_ms == mb_str.key_dwell_mu_ms


def test_return_rhythm_accepts_uuid():
    """is_weekly_returner / preferred_slot must not crash on UUID."""
    from ghosttraffic.behavior.return_rhythm import (
        is_weekly_returner, preferred_slot, rhythm_score,
    )
    import datetime as dt
    u = uuid.uuid4()
    # These should not raise
    is_weekly_returner(u)
    preferred_slot(u)
    rhythm_score(u, dt.datetime.now(dt.timezone.utc))
