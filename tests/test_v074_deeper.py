"""v0.12.74 — mark-native sweep + deeper leaks."""
import pathlib


def _src():
    return pathlib.Path(
        "src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")


def test_mark_native_helper_defined():
    s = _src()
    assert "window.__gt_mark_native = function" in s
    assert "Symbol.for('__gt_native_shim__')" in s


def test_all_shims_marked_native():
    """Every shim category should walk-mark its functions."""
    s = _src()
    assert "const M = window.__gt_mark_native" in s
    assert "const walkMark = " in s
    # Each shimmed object category marked
    for path in ["navigator.locks", "navigator.wakeLock",
                 "navigator.credentials", "navigator.virtualKeyboard",
                 "window.cookieStore", "window.trustedTypes",
                 "window.scheduler", "Document.prototype",
                 "HTMLElement.prototype", "HTMLDialogElement.prototype"]:
        assert path in s, f"shim mark missing for {path}"


def test_webgpu_adapter_shim():
    s = _src()
    assert "navigator.gpu.requestAdapter = async function" in s
    assert "isFallbackAdapter: false" in s
    assert "requestAdapterInfo" in s


def test_attach_internals_shim():
    s = _src()
    assert "HTMLElement.prototype.attachInternals" in s
    assert "setFormValue" in s


def test_custom_elements_whendefined():
    s = _src()
    assert "customElements.whenDefined" in s


def test_clipboard_write_read_shim():
    s = _src()
    assert "navigator.clipboard.write = async function" in s
    assert "navigator.clipboard.read = async function" in s


def test_native_tostring_patched():
    """toString returns [native code] for marked functions."""
    s = _src()
    assert "`function ${name}() { [native code] }`" in s
