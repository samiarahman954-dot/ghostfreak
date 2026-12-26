"""v0.12.73 — Chrome 131 feature-surface closure."""
import pathlib


def _src():
    return pathlib.Path(
        "src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")


def test_popover_api():
    s = _src()
    assert "togglePopover" in s
    assert "showPopover" in s
    assert "hidePopover" in s


def test_view_transitions_api():
    s = _src()
    assert "startViewTransition" in s
    assert "updateCallbackDone" in s
    assert "skipTransition" in s


def test_close_watcher_api():
    s = _src()
    assert "CloseWatcherShim" in s
    assert "requestClose" in s


def test_virtual_keyboard_api():
    s = _src()
    assert "virtualKeyboard" in s
    assert "overlaysContent" in s
    assert "boundingRect" in s


def test_locks_api():
    s = _src()
    assert "navigator.locks" in s
    assert "async request(name, options, callback)" in s


def test_compute_pressure_api():
    s = _src()
    assert "PressureObserver" in s
    assert "knownSources = ['cpu']" in s


def test_document_pip_api():
    s = _src()
    assert "documentPictureInPicture" in s
    assert "NotAllowedError" in s


def test_dialog_element_showmodal():
    s = _src()
    assert "HTMLDialogElement.prototype.showModal" in s


def test_css_supports_modern_features():
    s = _src()
    assert "CSS.supports =" in s
    assert "':has('" in s
    assert "'@container'" in s
    assert "'color-mix('" in s


def test_webgl_extensions_ordered():
    s = _src()
    assert "_realExtLists" in s
    assert "patchGL" in s
    assert "WEBGL_debug_renderer_info" in s
    # Three vendor lists
    assert s.count("ANGLE_instanced_arrays") >= 3


def test_clipboard_error_flow():
    s = _src()
    assert "navigator.clipboard.readText =" in s
    assert "'NotAllowedError'" in s


def test_accept_language_already_per_profile():
    """Not in stealth.py — in launcher.py. Verify wiring."""
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert 'profile.accept_language' in src
