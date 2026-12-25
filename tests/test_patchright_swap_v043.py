"""Regression: v0.12.43 switched browser engine playwright→patchright.

Patchright provides binary-level stealth patches:
 - JA3/JA4 TLS fingerprint matches real Chrome
 - CDP leak defences at binary level (not just JS)
 - __playwright__ globals absent from Chromium core
 - sourceURL=__playwright_evaluation_script__ tell stripped

Verifying imports point to patchright in all hot-path modules.
"""
import pathlib


HOT_PATH_MODULES = [
    "src/ghosttraffic/browser/controller.py",
    "src/ghosttraffic/browser/multi_tab.py",
    "src/ghosttraffic/journeys/entries/_base.py",
    "src/ghosttraffic/behavior/actor.py",
    "src/ghosttraffic/behavior/popad_nav.py",
    "src/ghosttraffic/behavior/post_click.py",
    "src/ghosttraffic/behavior/safe_click.py",
    "src/ghosttraffic/stealth_native/creepjs.py",
]


def test_hot_path_uses_patchright():
    for p in HOT_PATH_MODULES:
        text = pathlib.Path(p).read_text(encoding="utf-8")
        # Must import from patchright, not playwright.
        plw_imports = [
            ln for ln in text.splitlines()
            if "from playwright" in ln or "import playwright." in ln
        ]
        assert not plw_imports, (
            f"{p} still imports playwright: {plw_imports}"
        )
        # Must have at least one patchright import.
        pr_imports = [
            ln for ln in text.splitlines()
            if "from patchright" in ln
        ]
        assert pr_imports, f"{p} has no patchright import"


def test_server_installs_patchright_chromium():
    text = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert "patchright install chromium" in text
    assert "from patchright._impl._driver import" in text


def test_pyproject_declares_patchright():
    text = pathlib.Path("pyproject.toml").read_text(encoding="utf-8")
    assert "patchright" in text


def test_backend_spec_collects_patchright():
    text = pathlib.Path("build/backend.spec").read_text(encoding="utf-8")
    assert '"patchright"' in text
