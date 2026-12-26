"""v0.12.91 — reduce Direct / Unknown traffic share."""
import pathlib


def test_direct_weight_dropped():
    from ghosttraffic.journeys.registry import SOURCES
    assert SOURCES["direct"].default_weight <= 0.5, \
        f"direct weight {SOURCES['direct'].default_weight} too high"


def test_short_url_weight_bumped():
    from ghosttraffic.journeys.registry import SOURCES
    assert SOURCES["short_url"].default_weight >= 4.0


def test_bookmark_weight_bumped():
    from ghosttraffic.journeys.registry import SOURCES
    assert SOURCES["bookmark"].default_weight >= 3.0


def test_bookmark_now_uses_self_referrer():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/bookmark.py").read_text(encoding="utf-8")
    # Must use goto_with_referrer or set explicit self-referrer
    assert "goto_with_referrer" in body or 'referer="https:' in body
    assert "self_ref" in body or "self-referrer" in body.lower()


def test_runner_fallback_prefers_short_url_over_direct():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    # In the entry retry fallback block, short_url must appear
    # BEFORE the direct absolute-last-resort
    # Find first occurrence of each in the retry block
    retry_marker = "if not ok or block_reason:"
    assert retry_marker in body
    tail = body.split(retry_marker, 1)[1]
    # In first 2000 chars after marker, short_url should appear and precede direct
    window = tail[:3000]
    short_idx = window.find("enter_via_short_url")
    direct_idx = window.find("enter_direct")
    assert short_idx != -1, "enter_via_short_url not in retry block"
    assert direct_idx != -1, "enter_direct absent from fallback"
    assert short_idx < direct_idx, \
        f"short_url (pos {short_idx}) must precede direct (pos {direct_idx})"


def test_mid_session_recovery_uses_short_url():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    # v100 pushed ad-monitor setup into the same block; widen window
    target_block = body.split("elif step.kind == StepKind.target")[1][:2000]
    assert "enter_via_short_url" in target_block


def test_direct_ratio_in_sample_simulation():
    """Simulate 1000 entry samplings; direct should be ≤ 5% of picks."""
    import random
    from ghosttraffic.journeys.registry import sample_entry
    rng = random.Random(42)
    picks = []
    for _ in range(1000):
        picked = sample_entry(
            profile_geo="US", profile_device="desktop",
            has_keyword=True, rng=rng,
        )
        picks.append(picked)
    direct_pct = picks.count("direct") / len(picks)
    assert direct_pct <= 0.05, \
        f"direct still {direct_pct:.1%} of picks, target ≤5%"


def test_direct_ratio_with_no_keyword():
    """Even without keyword (search excluded), direct should stay low."""
    import random
    from ghosttraffic.journeys.registry import sample_entry
    rng = random.Random(42)
    picks = []
    for _ in range(1000):
        picked = sample_entry(
            profile_geo="US", profile_device="desktop",
            has_keyword=False, rng=rng,
        )
        picks.append(picked)
    direct_pct = picks.count("direct") / len(picks)
    assert direct_pct <= 0.10, \
        f"direct {direct_pct:.1%} too high (no-keyword case)"
