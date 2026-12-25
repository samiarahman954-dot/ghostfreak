"""v0.12.60 — round 6 leak closures."""
import pathlib


def test_webgl_shader_language_version_pinned():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # SHADING_LANGUAGE_VERSION = 0x8B8C
    assert "0x8B8C" in src
    assert "WebGL GLSL ES 1.0" in src
    assert "WebGL GLSL ES 3.00" in src


def test_webgl_extensions_list_pinned():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "WEBGL_EXT_STANDARD" in src
    # A few well-known extensions that must be in the pinned list
    assert "ANGLE_instanced_arrays" in src
    assert "WEBGL_debug_renderer_info" in src
    assert "KHR_parallel_shader_compile" in src


def test_matchmedia_override_present():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "window.matchMedia = function" in src
    assert "pointer: coarse" in src
    assert "hover: hover" in src
    assert "any-pointer" in src


def test_hasfocus_override_present():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "document.hasFocus = function" in src
    # 8% chance of unfocused state for this profile
    assert "92" in src


def test_stealth_script_still_builds():
    """Smoke — the JS template must still produce a valid init script."""
    from ghosttraffic.browser.stealth import _STEALTH_TEMPLATE
    js = _STEALTH_TEMPLATE
    # Basic size sanity
    assert len(js) > 10000
    # Our additions survived
    assert "WEBGL_EXT_STANDARD" in js
    assert "window.matchMedia = function" in js
    assert "document.hasFocus = function" in js
