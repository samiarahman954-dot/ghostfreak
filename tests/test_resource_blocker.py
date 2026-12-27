from __future__ import annotations

from ghosttraffic.browser.resource_blocker import MODES, _PIXEL


def test_mode_off_has_nothing():
    assert MODES["off"] == set()


def test_balanced_blocks_media_and_fonts():
    # v0.12.107 — images REMOVED from balanced (ads are images; blocking
    # them kills ad fills). Balanced now drops only media + fonts.
    assert "image" not in MODES["balanced"]
    assert "media" in MODES["balanced"]
    assert "font" in MODES["balanced"]
    assert "stylesheet" not in MODES["balanced"]


def test_ad_safe_mode_blocks_only_media():
    assert MODES["ad_safe"] == {"media"}


def test_aggressive_blocks_stylesheets_too():
    assert "stylesheet" in MODES["aggressive"]
    assert MODES["balanced"] <= MODES["aggressive"]


def test_pixel_is_valid_png_header():
    # First 8 bytes are the PNG signature
    assert _PIXEL[:8] == b"\x89PNG\r\n\x1a\n"
    # Ends with the IEND chunk
    assert _PIXEL.endswith(b"IEND\xaeB`\x82")
