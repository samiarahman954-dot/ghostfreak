from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest


def test_curl_impersonate_available_detects_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("GT_VENDOR_DIR", str(tmp_path))
    monkeypatch.delenv("GT_CURL_IMPERSONATE_PATH", raising=False)
    import importlib
    import ghosttraffic.stealth_native.http_client as hc
    importlib.reload(hc)
    assert hc.is_available() is False


def test_curl_impersonate_available_detects_present(monkeypatch, tmp_path):
    binary = tmp_path / "curl-impersonate" / "curl_chrome"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh\necho ok\n")
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR)

    monkeypatch.setenv("GT_VENDOR_DIR", str(tmp_path))
    monkeypatch.setenv("GT_CURL_IMPERSONATE_FLAVOR", "chrome")
    monkeypatch.delenv("GT_CURL_IMPERSONATE_PATH", raising=False)
    import importlib
    import ghosttraffic.stealth_native.http_client as hc
    importlib.reload(hc)
    assert hc.is_available() is True


def test_client_build_cmd_shape(monkeypatch, tmp_path):
    binary = tmp_path / "curl-impersonate" / "curl_chrome"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh")
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("GT_VENDOR_DIR", str(tmp_path))
    monkeypatch.setenv("GT_CURL_IMPERSONATE_FLAVOR", "chrome")

    import importlib
    import ghosttraffic.stealth_native.http_client as hc
    importlib.reload(hc)
    client = hc.ImpersonateClient(binary=binary, proxy="http://u:p@proxy:8080")
    cmd = client._build_cmd(
        "POST", "https://example.com", {"X-Test": "1"}, b"body",
    )
    assert str(binary) in cmd
    assert "-X" in cmd and "POST" in cmd
    assert "--proxy" in cmd and "http://u:p@proxy:8080" in cmd
    assert "-H" in cmd and "X-Test: 1" in cmd
    assert "--data-binary" in cmd
    assert cmd[-1] == "https://example.com"


def test_response_parses_header_block():
    from ghosttraffic.stealth_native.http_client import ImpersonateResponse

    # Smoke: object round-trips its fields.
    r = ImpersonateResponse(
        status=200, headers={"Content-Type": "text/plain"}, body=b"hi", url="https://x"
    )
    assert r.status == 200
    assert r.text() == "hi"


def test_patched_chromium_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path))
    import importlib
    import ghosttraffic.stealth_native.patches as pt
    importlib.reload(pt)
    assert pt.patched_chromium_path() is None
    assert pt.chromium_is_patched() is False


def test_patched_chromium_detected(monkeypatch, tmp_path):
    cr = tmp_path / "chromium-1180"
    cr.mkdir()
    (cr / ".rebrowser-patched").write_text("ok")
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path))

    import importlib
    import ghosttraffic.stealth_native.patches as pt
    importlib.reload(pt)
    assert pt.patched_chromium_path() == cr
    assert pt.chromium_is_patched() is True
