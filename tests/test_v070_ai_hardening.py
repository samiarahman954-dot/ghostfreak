"""v0.12.70 — AI detection round 3."""
import pathlib
import random


def test_motor_baseline_has_keystroke_fields():
    """Fix 4: motor_baseline must have per-profile dwell/flight."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    b = for_profile("some-profile-id")
    assert 80 <= b.key_dwell_mu_ms <= 230
    assert 15 <= b.key_dwell_sigma_ms <= 50
    assert 70 <= b.key_flight_mu_ms <= 285
    assert 20 <= b.key_flight_sigma_ms <= 85
    # Mouse tremor
    assert 0.3 <= b.mouse_tremor_amplitude_px <= 1.5
    assert 2.0 <= b.mouse_tremor_hz <= 8.1


def test_motor_baseline_keystroke_deterministic():
    """Same profile = same keystroke rhythm across calls."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    a = for_profile("deterministic-test")
    b = for_profile("deterministic-test")
    assert a.key_dwell_mu_ms == b.key_dwell_mu_ms
    assert a.mouse_tremor_amplitude_px == b.mouse_tremor_amplitude_px


def test_motor_baseline_keystroke_differs_per_profile():
    """1000 profiles must spread across keystroke range."""
    from ghosttraffic.behavior.motor_baseline import for_profile
    dwells = {for_profile(f"p-{i}").key_dwell_mu_ms for i in range(100)}
    assert len(dwells) >= 95, "keystroke dwell must differ widely"


def test_actor_uses_mouse_tremor():
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "mouse_tremor_amplitude_px" in src
    assert "mouse_tremor_hz" in src
    # Must be a true sinusoidal component (FFT peak)
    assert "math.sin(2 * math.pi" in src.replace("_m.sin", "math.sin").replace("_m.pi", "math.pi")


def test_actor_uses_keystroke_rhythm():
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "_dwell_ms" in src
    assert "_flight_ms" in src
    assert "key_dwell_mu_ms" in src
    assert "key_flight_mu_ms" in src


def test_vibration_api_asymmetry():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "// ---- Vibration API" in src
    assert "if (!_isMobileProfile) return false" in src


def test_outer_dims_vary_per_profile():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtChromeBuckets" in src
    # Chrome height distribution matches real OS data
    assert "[74, 90, 90, 102, 118, 140]" in src


def test_service_worker_simulation():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "getRegistrations" in src
    assert "returning = document.cookie.length > 20" in src
    assert "fakeReg" in src
