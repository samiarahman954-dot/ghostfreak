"""v0.12.68 — return-rhythm temporal coupling + nice-to-haves."""
import datetime as dt
import pathlib


def test_return_rhythm_fraction():
    """Roughly 15% of profiles should be weekly returners."""
    from ghosttraffic.behavior.return_rhythm import is_weekly_returner
    returners = sum(1 for i in range(1000)
                    if is_weekly_returner(f"profile-{i}"))
    # Target 15% ± 3% tolerance
    assert 120 <= returners <= 180, f"returner count off: {returners}"


def test_returner_is_deterministic():
    from ghosttraffic.behavior.return_rhythm import is_weekly_returner
    for _ in range(5):
        assert is_weekly_returner("same-id") == is_weekly_returner("same-id")


def test_preferred_slot_ranges():
    from ghosttraffic.behavior.return_rhythm import preferred_slot
    for i in range(100):
        dow, hour = preferred_slot(f"p-{i}")
        assert 0 <= dow < 7
        assert 0 <= hour < 24


def test_rhythm_score_nonreturner_is_zero():
    from ghosttraffic.behavior.return_rhythm import (
        rhythm_score, is_weekly_returner
    )
    # Find a non-returner
    for i in range(1000):
        pid = f"skip-{i}"
        if not is_weekly_returner(pid):
            s = rhythm_score(pid, dt.datetime.now(dt.timezone.utc))
            assert s == 0.0, "non-returner should score 0"
            break
    else:
        raise AssertionError("no non-returner found in 1000 trials")


def test_rhythm_score_returner_at_slot_scores_one():
    from ghosttraffic.behavior.return_rhythm import (
        rhythm_score, is_weekly_returner, preferred_slot
    )
    # Find a returner
    for i in range(1000):
        pid = f"ret-{i}"
        if is_weekly_returner(pid):
            dow, hour = preferred_slot(pid)
            # Build a datetime that matches the slot exactly
            d = dt.date(2026, 12, 7)  # Monday 2026-12-07
            while d.weekday() != dow:
                d += dt.timedelta(days=1)
            match = dt.datetime.combine(
                d, dt.time(hour, 0), tzinfo=dt.timezone.utc)
            s = rhythm_score(pid, match)
            assert s == 1.0, f"perfect slot should score 1.0, got {s}"
            return
    raise AssertionError("no returner found in 1000 trials")


def test_vault_imports_rhythm_score():
    src = pathlib.Path("src/ghosttraffic/profiles/vault.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.behavior.return_rhythm import rhythm_score" in src


def test_swipe_fires_pointer_events():
    """Fix 10: mobile swipes must dispatch real PointerEvent series."""
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    for evt in ("pointerdown", "pointermove", "pointerup"):
        assert evt in src, f"swipe should dispatch {evt}"
    assert "pointerType: 'touch'" in src


def test_scroll_snap_micro_adjustment():
    """Fix 11: scrolls over 400px should sometimes snap-align content block."""
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "snap-to-content" in src
    assert "getBoundingClientRect" in src
    assert "self.rng.random() < 0.25" in src
