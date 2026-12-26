"""v0.12.104 — Veloz theme module for chef's exact site layout."""
import pathlib
import sys
sys.path.insert(0, "src")


def test_veloz_theme_module_exists():
    from ghosttraffic.behavior.veloz_theme import (
        VELOZ_AD_SLOT_IDS, VELOZ_SLOT_SELECTORS,
        VELOZ_CLICKABLES, VELOZ_SMARTLINK_SELECTORS,
        is_veloz_site, get_veloz_summary,
    )
    assert callable(is_veloz_site)
    assert callable(get_veloz_summary)


def test_all_9_veloz_slot_ids_present():
    from ghosttraffic.behavior.veloz_theme import VELOZ_AD_SLOT_IDS
    expected = {"header", "in_article", "after_article",
                "sidebar_top", "sidebar_sticky", "in_feed",
                "anchor", "footer", "manual"}
    assert set(VELOZ_AD_SLOT_IDS) == expected


def test_smartlink_selectors_cover_sponsored_links():
    """Veloz smartlink <a> always has rel='sponsored nofollow noopener'."""
    from ghosttraffic.behavior.veloz_theme import VELOZ_SMARTLINK_SELECTORS
    selectors = ",".join(VELOZ_SMARTLINK_SELECTORS)
    assert "a.button" in selectors
    assert 'rel*="sponsored"' in selectors


def test_clickables_cover_post_navigation():
    """Our click targets must match what chef's posts expose."""
    from ghosttraffic.behavior.veloz_theme import VELOZ_CLICKABLES
    selectors = ",".join(VELOZ_CLICKABLES)
    assert ".card-title a" in selectors
    assert ".card-img a" in selectors
    assert ".hero-title a" in selectors


def test_monitor_includes_veloz_fingerprint_fields():
    """Monitor's result dict must include v104 Veloz theme fields."""
    body = pathlib.Path("src/ghosttraffic/behavior/ad_render_monitor.py").read_text()
    for field in ("veloz_is_veloz", "veloz_slot_ids",
                  "veloz_smartlinks", "veloz_cards",
                  "veloz_anchor_bar", "veloz_template_count"):
        assert field in body, f"monitor result missing {field}"


def test_detection_js_valid():
    from ghosttraffic.behavior.veloz_theme import _VELOZ_DETECT_JS
    assert "() =>" in _VELOZ_DETECT_JS
    assert "data-slot" in _VELOZ_DETECT_JS
    assert "smartlink" in _VELOZ_DETECT_JS.lower()
    # Balanced braces
    assert _VELOZ_DETECT_JS.count("{") == _VELOZ_DETECT_JS.count("}")
    assert _VELOZ_DETECT_JS.count("(") == _VELOZ_DETECT_JS.count(")")
