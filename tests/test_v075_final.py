"""v0.12.75 — final realistic signals."""
import pathlib


def _src():
    return pathlib.Path(
        "src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")


def test_prefers_color_scheme_distribution():
    s = _src()
    assert "_prefersDark" in s
    assert "prefers-color-scheme: dark" in s
    assert "< 90" in s, "35% dark users distribution"


def test_prefers_reduced_motion():
    s = _src()
    assert "_reduceMotion" in s
    assert "prefers-reduced-motion: reduce" in s


def test_touch_force_radius_mobile():
    s = _src()
    assert "_OrigTouch.prototype, prop" in s
    assert "['radiusX', 'radiusY', 'rotationAngle', 'force']" in s
    assert "safari_ios" in s


def test_settimeout_4ms_clamp():
    s = _src()
    assert "window.setTimeout = function" in s
    assert "Math.max(d, 4)" in s


def test_raf_16ms_cadence():
    s = _src()
    assert "requestAnimationFrame = function" in s
    assert "elapsed >= 16" in s


def test_connection_onchange_mobile():
    s = _src()
    assert "navigator.connection.dispatchEvent(ev)" in s
    assert "changesToFire" in s


def test_orientation_change_mobile():
    s = _src()
    assert "screen.orientation" in s
    assert "Math.random() < 0.08" in s
