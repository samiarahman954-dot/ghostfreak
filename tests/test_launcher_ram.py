from __future__ import annotations

import pytest

from ghosttraffic.browser.launcher import (
    CHROME_FLAGS_BASE, CHROME_FLAGS_RAM_LITE, CHROME_FLAGS_RAM_ULTRA,
    launch_args, launch_options,
)


class _FakeDeviceType:
    value = "desktop"


class _FakeProfile:
    """Minimal duck-typed Profile stand-in for launcher unit tests."""
    def __init__(self):
        self.device_type = _FakeDeviceType()
        self.languages = ["en-US"]
        self.screen_width = 1920
        self.screen_height = 1080


@pytest.fixture
def desktop_profile():
    return _FakeProfile()


def test_normal_mode_does_not_apply_ram_flags(desktop_profile):
    args = launch_args(desktop_profile, ram_lite=False)
    for f in CHROME_FLAGS_RAM_LITE:
        assert f not in args, f"ram-lite flag leaked into normal mode: {f}"


def test_ram_lite_appends_memory_flags(desktop_profile):
    # v0.12.107 — ram_lite keeps GPU/WebGL ON (ads need them); only
    # GT_RAM_MODE_ULTRA opts into the GPU-killer flags.
    args = launch_args(desktop_profile, ram_lite=True)
    assert any(a.startswith("--js-flags=--max-old-space-size") for a in args)
    assert "--disable-gpu" not in args
    assert "--disable-webgl" not in args


def test_env_default_resolves(monkeypatch, desktop_profile):
    monkeypatch.setenv("GT_RAM_MODE", "low")
    args = launch_args(desktop_profile)  # env-driven
    # default ram_lite path — no GPU kill (ads load)
    assert "--disable-gpu" not in args


def test_ram_ultra_opt_in_kills_gpu(monkeypatch, desktop_profile):
    # v0.12.107 — only the explicit ultra opt-in nukes the GPU stack
    monkeypatch.setenv("GT_RAM_MODE_ULTRA", "1")
    args = launch_args(desktop_profile, ram_lite=True)
    assert "--disable-gpu" in args
    assert "--disable-webgl" in args


def test_launch_options_includes_args(desktop_profile):
    opts = launch_options(desktop_profile, ram_lite=True)
    assert opts["headless"] is True
    assert any("max-old-space-size" in a for a in opts["args"])


def test_dedup_does_not_double_add(desktop_profile):
    args = launch_args(desktop_profile, ram_lite=True)
    # No single flag should appear more than twice (cross-set check)
    for f in CHROME_FLAGS_RAM_LITE:
        assert args.count(f) == 1
