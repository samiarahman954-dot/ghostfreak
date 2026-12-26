"""v0.12.68 — AI anti-detection hardening suite."""
import random
import pathlib


# ============ Fix 1: Inertial scroll ============

def test_inertial_scroll_decays():
    from ghosttraffic.behavior.scroll import scroll_chunks_inertial
    rng = random.Random(42)
    chunks = scroll_chunks_inertial(2000, rng, impulse_mu=420, impulse_sigma=60)
    assert len(chunks) >= 3, "should produce multiple events"
    # Velocities should be monotonically non-increasing (minus small noise)
    deltas = [abs(d) for d, _ in chunks[:5]]  # first 5
    # At least the late deltas should be smaller than early ones (decay).
    assert deltas[-1] < deltas[0], \
        f"no decay detected: {deltas}"


def test_scroll_pauses_grow_as_velocity_drops():
    from ghosttraffic.behavior.scroll import scroll_chunks_inertial
    rng = random.Random(42)
    chunks = scroll_chunks_inertial(3000, rng)
    pauses = [p for _, p in chunks]
    # Mean pause in the second half should exceed the first half.
    half = len(pauses) // 2
    if half >= 2:
        early = sum(pauses[:half]) / half
        late = sum(pauses[half:]) / (len(pauses) - half)
        assert late > early, f"pauses should grow: early={early:.1f}, late={late:.1f}"


def test_scroll_api_backward_compat():
    """scroll_chunks (old API name) must still work and delegate."""
    from ghosttraffic.behavior.scroll import scroll_chunks
    rng = random.Random(42)
    out = scroll_chunks(1500, rng)
    assert len(out) > 0
    assert all(d > 0 for d, _ in out), "positive input should yield positive deltas"


# ============ Fix 2: Idle events ============

def test_idle_events_module_exists():
    from ghosttraffic.behavior.idle_events import (
        emit_background_activity, background_loop
    )
    assert callable(emit_background_activity)
    assert callable(background_loop)


def test_idle_events_js_mentions_real_events():
    src = pathlib.Path("src/ghosttraffic/behavior/idle_events.py").read_text(encoding="utf-8")
    # JS fires: visibilitychange, blur/focus, mouseout, keydown, wheel
    for evt in ("visibilitychange", "blur", "focus",
                "mouseout", "keydown", "wheel"):
        assert evt in src, f"idle_events should fire {evt}"


def test_runner_wires_background_loop():
    src = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "background_loop" in src
    assert "asyncio.create_task(background_loop" in src


# ============ Fix 3: Motor baseline ============

def test_motor_baseline_deterministic():
    from ghosttraffic.behavior.motor_baseline import for_profile
    a1 = for_profile("profile-xyz-123")
    a2 = for_profile("profile-xyz-123")
    assert a1 == a2, "same profile id must produce identical baseline"


def test_motor_baseline_differs_across_profiles():
    from ghosttraffic.behavior.motor_baseline import for_profile
    baselines = [for_profile(f"p-{i}") for i in range(50)]
    # No two profiles should share the same click_latency_mu (collision < 0.1%)
    latencies = {b.click_latency_mu_ms for b in baselines}
    assert len(latencies) >= 48, \
        "motor baselines should differ widely per profile"


def test_motor_baseline_ranges():
    from ghosttraffic.behavior.motor_baseline import for_profile
    b = for_profile("some-profile")
    assert 180 <= b.click_latency_mu_ms <= 520
    assert 30 <= b.click_latency_sigma_ms <= 90
    assert 0.85 <= b.scroll_momentum_bias <= 1.25
    assert 0.80 <= b.scroll_pause_bias <= 1.30
    assert 80 <= b.decision_latency_mu_ms <= 300
    assert 0.005 <= b.double_click_prob <= 0.050


def test_actor_uses_motor_baseline():
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.behavior.motor_baseline import for_profile" in src
    assert "mb.click_latency_mu_ms" in src
    assert "mb.scroll_momentum_bias" in src
    assert "mb.double_click_prob" in src


# ============ Fix 4: Decision latency jitter ============

def test_decision_latency_at_cta():
    src = pathlib.Path("src/ghosttraffic/behavior/post_click.py").read_text(encoding="utf-8")
    assert "decision_latency_mu_ms" in src, \
        "CTA click should use per-profile decision latency"
    assert "mb.decision_latency_mu_ms" in src


# ============ Fix 5: Micro-interactions ============

def test_micro_interactions_module():
    from ghosttraffic.behavior.micro_interactions import (
        maybe_select_text, maybe_right_click, sprinkle
    )
    assert callable(maybe_select_text)
    assert callable(maybe_right_click)
    assert callable(sprinkle)


def test_runner_wires_sprinkle():
    src = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.behavior.micro_interactions" in src
    assert "await sprinkle(actor," in src


# ============ Fix 6: Battery drift ============

def test_battery_drift_in_stealth_js():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtBatteryStart" in src
    assert "_gtBatteryDrift" in src
    # Must drain, not stay static
    assert "0.02 / 15.0" in src, "should drain 2% per 15min"


# ============ Fix 7: Permissions variance ============

def test_permissions_vary_per_profile():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # Must use FP.seed_hash to pick per-profile permissions
    assert "FP.seed_hash" in src
    for perm in ("notifications", "geolocation", "camera",
                 "microphone", "clipboard-read"):
        assert perm in src, f"permission {perm} should be in variance map"


def test_fp_dict_includes_seed_hash():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert '"seed_hash": _seed_int' in src
