from __future__ import annotations

from ghosttraffic.browser.resource_blocker import MODES, _PIXEL


def test_mode_off_has_nothing():
    assert MODES["off"] == set()


def test_balanced_blocks_images_media_fonts():
    assert "image" in MODES["balanced"]
    assert "media" in MODES["balanced"]
    assert "font" in MODES["balanced"]
    assert "stylesheet" not in MODES["balanced"]   # keep CSS on


def test_aggressive_blocks_stylesheets_too():
    assert "stylesheet" in MODES["aggressive"]
    assert MODES["balanced"] <= MODES["aggressive"]


def test_pixel_is_valid_png_header():
    # First 8 bytes are the PNG signature
    assert _PIXEL[:8] == b"\x89PNG\r\n\x1a\n"
    # Ends with the IEND chunk
    assert _PIXEL.endswith(b"IEND\xaeB`\x82")
