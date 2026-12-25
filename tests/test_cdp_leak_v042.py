"""Regression: CDP leak defences (v0.12.42)."""
import inspect
import ghosttraffic.browser.stealth as st


def _src():
    return inspect.getsource(st)


def test_cdp_runtime_enable_defence():
    s = _src()
    assert "origStackDesc" in s, (
        "Error.prototype.stack must be owned to neutralize the "
        "CDP Runtime.enable probe"
    )


def test_playwright_globals_scrubbed():
    s = _src()
    required = ["__playwright__", "__pwInitScripts__", "__nightmare"]
    for name in required:
        assert f"'{name}'" in s, f"must scrub window.{name}"


def test_sourceurl_evaluation_script_stripped():
    s = _src()
    assert "__playwright_evaluation_script__" in s
    assert "Function.prototype.toString = patched" in s, (
        "Function.prototype.toString must be patched to strip "
        "the sourceURL eval tell"
    )


def test_stealth_status_endpoint_exists():
    from ghosttraffic.api import routes
    src = inspect.getsource(routes)
    assert "def stealth_status" in src
    assert '"/stealth/status"' in src
