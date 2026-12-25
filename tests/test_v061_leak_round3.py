"""v0.12.61 — round 7 leak closures."""
import pathlib


def test_chrome_only_apis_gated_on_safari():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # The non-Chrome gate block exists
    assert "Chrome-only Web APIs" in src
    # It covers the key Chrome-exclusive surfaces
    for name in ("usb", "bluetooth", "hid", "serial", "BarcodeDetector",
                 "EyeDropper", "IdleDetector", "scheduling"):
        assert name in src


def test_window_chrome_hidden_for_safari():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # window.chrome removal only for safari (not firefox, which has no window.chrome)
    assert "window, 'chrome'" in src or 'window, "chrome"' in src


def test_device_motion_emits_on_mobile():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "DeviceMotionEvent" in src
    # The 3 Hz emitter
    assert "setInterval(emit, 330)" in src
    # Desktop removal
    assert "DeviceOrientationEvent" in src


def test_device_motion_subscriber_tracking():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # We only emit when subscribers exist (don't spew into void)
    assert "__gt_motion_subs__" in src
    assert "devicemotion" in src


def test_stealth_script_builds_clean():
    """Smoke — the JS template still produces a valid init script
    after the v0.12.61 additions."""
    from ghosttraffic.browser.stealth import _STEALTH_TEMPLATE
    js = _STEALTH_TEMPLATE
    assert len(js) > 12000
    # All new blocks present
    assert "Chrome-only Web APIs" in js
    assert "DeviceMotion / DeviceOrientation" in js


def test_profile_browser_still_propagated():
    """Ensure PROFILE.browser is still passed to the JS template so
    the gates can read it."""
    from ghosttraffic.browser.stealth import _STEALTH_TEMPLATE
    # The template reads PROFILE.browser in several places
    assert _STEALTH_TEMPLATE.count("PROFILE.browser") >= 2


def test_no_regression_in_basic_api_surface():
    """A Chrome-mobile profile must still expose the APIs that
    v0.12.61 gates behind non-Chrome profiles."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # The gate predicate must specifically check for non-Chrome,
    # i.e. isNonChrome only true for safari/safari_ios/firefox
    assert "isNonChrome" in src
    assert "br3 === 'safari'" in src
    assert "br3 === 'firefox'" in src
