"""Regression: additional fingerprint leak surfaces (v0.12.31).

Deep audit found 5 more leak categories any advanced detector checks:

1. performance.memory — Chrome-only, present under Safari UA = tell
2. Notification class — absent on iOS Safari, present = tell
3. navigator.gpu (WebGPU) — limited on Safari, Chrome stable
4. navigator.pdfViewerEnabled — desktop true, mobile false
5. window.outerWidth/outerHeight — 0 in headless = instant flag
"""
from __future__ import annotations

from ghosttraffic.browser.stealth import _STEALTH_TEMPLATE


def test_performance_memory_deleted_non_chrome():
    src = _STEALTH_TEMPLATE
    assert "delete window.performance.memory" in src
    assert ("Performance.prototype, 'memory'" in src)


def test_notification_deleted_ios_safari():
    src = _STEALTH_TEMPLATE
    assert "window, 'Notification'" in src
    assert "br2 === 'safari_ios'" in src


def test_webgpu_deleted_ios_safari():
    src = _STEALTH_TEMPLATE
    assert "delete navigator.gpu" in src
    assert ("Navigator.prototype, 'gpu'" in src)


def test_pdf_viewer_enabled_matches_device():
    src = _STEALTH_TEMPLATE
    assert "pdfViewerEnabled" in src
    assert "PROFILE.device_type !== 'mobile'" in src


def test_outer_dimensions_normalized():
    src = _STEALTH_TEMPLATE
    assert "window.outerWidth === 0 || window.outerHeight === 0" in src
    assert "window, 'outerWidth'" in src
    assert "window, 'outerHeight'" in src
