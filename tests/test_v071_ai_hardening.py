"""v0.12.71 — AI detection round 4."""
import pathlib


def test_navigation_timing_jitter():
    """Fix 1: Navigation Timing must synthesize realistic residential jitter."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtDnsMs" in src
    assert "_gtTcpMs" in src
    assert "_gtTlsMs" in src
    # DNS range matches real residential 15-80ms
    assert "15 + ((_gtSeed >> 3) & 0xff) * 65" in src
    # Must wrap getEntriesByType with navigation-only logic
    assert "if (type !== 'navigation'" in src
    assert "domainLookupStart" in src
    assert "secureConnectionStart" in src


def test_media_capabilities_decoding_info():
    """Fix 2: decodingInfo must differentiate mobile vs desktop."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "mediaCapabilities.decodingInfo" in src
    assert "powerEfficient" in src
    assert "if (!_isMobile) return real" in src
    # Mobile-specific thresholds
    assert "highRes" in src
    assert "highBit" in src


def test_scheduler_api_shim():
    """Fix 3: scheduler.postTask shim present for Chrome version claims."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "if (!window.scheduler)" in src
    assert "postTask" in src
    assert "'background': 50" in src
    assert "'user-visible': 5" in src
    assert "'user-blocking': 1" in src


def test_long_hidden_tab_simulation():
    """Fix 4: tab goes hidden 5-30s once per session at 20% probability."""
    src = pathlib.Path("src/ghosttraffic/behavior/idle_events.py").read_text(encoding="utf-8")
    assert "_emit_long_hidden" in src
    assert "long_hidden_fired" in src
    assert "rng.uniform(5.0, 30.0)" in src
    # Should toggle hidden → visible with correct event names
    assert "visibilitychange" in src
    assert "FocusEvent('blur')" in src
    assert "FocusEvent('focus')" in src


def test_device_pixel_ratio_snapping():
    """Fix 5: DPR must snap to real OS buckets."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_realRatios" in src
    assert "[1, 1.25, 1.33, 1.5, 1.75, 2, 2.5, 2.625, 2.75, 3]" in src
    assert "if (_snapDist > 0.01)" in src
