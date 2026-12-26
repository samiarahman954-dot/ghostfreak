"""v0.12.69 — AI detection hardening round 2."""
import pathlib


def test_performance_memory_drifts_for_chrome():
    """Fix A: Chrome profiles must have drifting performance.memory."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtMemStart" in src, "memory drift start timestamp missing"
    assert "usedJSHeapSize" in src
    assert "_gtMemBase" in src
    assert "growthRate" in src, "growth rate per minute missing"


def test_performance_memory_hidden_for_safari_firefox():
    """Non-Chrome profiles must NOT expose performance.memory."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # The delete must come before the else branch that installs the getter
    assert "br1 === 'safari'" in src
    assert "delete window.performance.memory" in src


def test_popad_click_has_hover_settle():
    """Fix B: popad clicks must hover-settle before firing click."""
    src = pathlib.Path("src/ghosttraffic/behavior/popad_nav.py").read_text(encoding="utf-8")
    assert "element.hover" in src
    assert "60, 200" in src, "hover-settle pause range missing"


def test_audio_samplerate_drifts_per_profile():
    """Fix C: AudioContext.sampleRate must drift per-profile."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtDrift" in src
    assert "AC.prototype, 'sampleRate'" in src
    assert "FP.seed_hash" in src


def test_device_memory_clamped_to_chrome_buckets():
    """Fix D: deviceMemory must snap to [0.25, 0.5, 1, 2, 4, 8]."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtMemBuckets" in src
    assert "[0.25, 0.5, 1, 2, 4, 8]" in src
    assert "if (raw >= 8) return 8" in src


def test_scroll_has_io_dwell_pauses():
    """Fix E: scroll must insert IO settle pauses every 5-7 chunks."""
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "chunks_since_dwell" in src
    assert "self.rng.randint(5, 7)" in src
    assert "self.rng.uniform(400, 900)" in src, \
        "IO settle pause duration missing"
