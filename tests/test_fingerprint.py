from __future__ import annotations

from types import SimpleNamespace

from ghosttraffic.browser.fingerprint import derive


def _p(**kw):
    base = dict(
        browser=SimpleNamespace(value="chrome"),
        device_type=SimpleNamespace(value="desktop"),
        canvas_seed=12345, webgl_seed=67890, audio_seed=42,
        client_rects_seed=99, gpu_vendor="Google Inc. (NVIDIA)",
        gpu_renderer="ANGLE (NVIDIA, NVIDIA GeForce RTX 3060, D3D11)",
        device_memory_gb=16, cpu_cores=8,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_derive_is_deterministic():
    a = derive(_p())
    b = derive(_p())
    assert a == b


def test_chrome_default_webgl_strings():
    fp = derive(_p(browser=SimpleNamespace(value="chrome")))
    assert fp.webgl_vendor == "WebKit"
    assert fp.webgl_renderer == "WebKit WebGL"
    assert "NVIDIA" in fp.webgl_unmasked_renderer


def test_firefox_webgl_strings():
    fp = derive(_p(browser=SimpleNamespace(value="firefox")))
    assert fp.webgl_vendor == "Mozilla"
    assert fp.webgl_renderer == "Mozilla"


def test_mobile_has_no_plugins():
    fp = derive(_p(browser=SimpleNamespace(value="safari_ios"),
                   device_type=SimpleNamespace(value="mobile")))
    assert fp.plugins == []


def test_canvas_noise_bounded():
    fp = derive(_p())
    assert 0 <= fp.canvas_noise_r <= 3
    assert 0 <= fp.canvas_noise_g <= 3
    assert 0 <= fp.canvas_noise_b <= 3
    assert 0 <= fp.canvas_noise_a <= 1
