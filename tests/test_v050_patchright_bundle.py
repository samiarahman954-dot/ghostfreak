"""v0.12.50 — patchright chromium MUST be bundled in Windows installer."""
import pathlib


def test_workflow_installs_patchright_chromium():
    wf = pathlib.Path(".github/workflows/build-windows-exe.yml").read_text(encoding="utf-8")
    assert "python -m patchright install chromium" in wf, (
        "Workflow must install patchright's chromium fork, "
        "not just playwright's vanilla chromium"
    )
    assert "Patchright chromium (primary stealth engine)" in wf


def test_workflow_hard_fails_if_patchright_missing():
    wf = pathlib.Path(".github/workflows/build-windows-exe.yml").read_text(encoding="utf-8")
    # The stage step must EXPLICITLY check patchright chromium was staged
    # and fail the build if it's missing — silent fallback to vanilla
    # would mean chef gets a non-stealth build with no warning.
    assert "chromium-patchright-*" in wf
    assert "patchright chromium MISSING" in wf


def test_workflow_glob_covers_both_chromiums():
    wf = pathlib.Path(".github/workflows/build-windows-exe.yml").read_text(encoding="utf-8")
    # The copy loop must glob 'chromium*' to catch both playwright's
    # vanilla folder AND patchright's patched folder.
    assert "'chromium*'" in wf, (
        "Stage glob must match both chromium-<rev> and chromium-patchright-<rev>"
    )
