"""Regression: 3 fingerprint gaps closed in v0.12.41.

Each test reads the stealth init-script source and verifies a hook
is present. Headless-Chrome detection in 2026 heavily relies on
navigator.permissions.query, mediaDevices.enumerateDevices and
navigator.storage.estimate — all 3 return bot-tell values if
unpatched."""
import inspect
import ghosttraffic.browser.stealth as st


def _src():
    return inspect.getsource(st)


def test_permissions_query_patched():
    s = _src()
    assert "navigator.permissions.query" in s, (
        "stealth must override navigator.permissions.query — "
        "headless Chrome returns 'denied' for notifications, real "
        "browsers return 'default'"
    )
    assert "state: 'default'" in s, (
        "notifications permission must return 'default' state"
    )


def test_media_devices_patched():
    s = _src()
    assert "navigator.mediaDevices.enumerateDevices" in s, (
        "stealth must override mediaDevices.enumerateDevices — "
        "headless returns [], real browser returns audioinput + "
        "videoinput + audiooutput entries"
    )
    assert "audioinput" in s and "videoinput" in s


def test_storage_estimate_patched():
    s = _src()
    assert "navigator.storage.estimate" in s, (
        "stealth must override storage.estimate — headless quota "
        "is suspiciously round (120 GB), real browsers drift"
    )
    # quota should be a specific non-round number
    assert "299661844480" in s
