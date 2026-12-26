"""v0.12.72 — EXHAUSTIVE Chrome 131 API surface closure."""
import pathlib


def _src():
    return pathlib.Path(
        "src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")


def test_cookiestore_api_present():
    s = _src()
    assert "if (!window.cookieStore" in s
    assert "window.cookieStore" in s
    assert "get(nameOrOpts)" in s


def test_credentials_api_present():
    s = _src()
    assert "if (!navigator.credentials" in s
    assert "Navigator.prototype, 'credentials'" in s


def test_offscreencanvas_shim():
    s = _src()
    assert "typeof OffscreenCanvas" in s
    assert "transferControlToOffscreen" in s


def test_abort_signal_timeout_any():
    s = _src()
    assert "AbortSignal.timeout = function" in s
    assert "AbortSignal.any = function" in s


def test_trusted_types_api():
    s = _src()
    assert "if (!window.trustedTypes" in s
    assert "createPolicy" in s
    assert "TrustedHTML" in s


def test_compression_stream():
    s = _src()
    assert "typeof CompressionStream" in s
    assert "DecompressionStream" in s


def test_installed_related_apps():
    s = _src()
    assert "getInstalledRelatedApps" in s


def test_app_badge():
    s = _src()
    assert "setAppBadge" in s
    assert "clearAppBadge" in s


def test_wake_lock():
    s = _src()
    assert "if (!navigator.wakeLock" in s
    assert "async request(type)" in s


def test_performance_now_precision_100us():
    s = _src()
    assert "Math.round(_origNow.call(this) * 10) / 10" in s, \
        "performance.now must round to 100µs (Chrome default)"


def test_keyboard_layout_map():
    s = _src()
    assert "navigator.keyboard" in s
    assert "getLayoutMap" in s
    assert "_layoutUS" in s


def test_intl_datetimeformat_timezone_consistency():
    s = _src()
    assert "PatchedDTF" in s
    assert "_profileTz" in s
    assert "options.timeZone = _profileTz" in s


def test_document_hasfocus_respects_visibility():
    s = _src()
    assert "Document.prototype.hasFocus" in s
    assert "if (document.visibilityState === 'hidden') return false" in s
