"""v0.12.99 — Chrome flag ad API restoration + Adsterra rotating
serving domains added to allowlist. Two separate fixes that together
unblock real ad delivery:

1. Chrome launch args were disabling AttributionReporting, Topics,
   Fledge, InterestGroupStorage — Chrome Privacy Sandbox ad APIs that
   real Chrome users have on by default. Ad networks feature-detect
   these; if absent, they refuse to serve. Removed from base flags.

2. Chef's actual Adsterra ad code uses bauval.org, abscloud.org — ad
   serving domains Adsterra rotates to defeat adblockers. Not in our
   original AD_NETWORK_HOSTS. Added these plus common siblings.
"""
import pathlib
import sys
sys.path.insert(0, "src")


def test_chrome_flags_no_longer_disable_ad_apis():
    body = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    # These ad-platform features MUST NOT be in any --disable-features
    forbidden = (
        "AttributionReporting",
        "BrowsingTopics",
        "FledgeInterestGroupAPI",
        "InterestGroupStorage",
        "NetworkErrorLogging",
    )
    for feat in forbidden:
        assert feat not in body, (
            f"{feat} is disabled in launcher — breaks ad delivery. "
            "Real Chrome has these enabled; ad networks detect their "
            "absence and refuse to serve."
        )


def test_chrome_flags_no_longer_disable_pings():
    """--no-pings disables <a ping=> which Adsterra uses for click tracking."""
    body = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    # Should not be in BASE flags — pings are click tracking
    # (still OK if ram_lite extras include it for RAM savers)
    base_section = body.split("CHROME_FLAGS_BASE")[1].split("# RAM-saver")[0]
    assert "--no-pings" not in base_section


def test_adsterra_rotating_domains_allowlisted():
    """Chef's actual ad code served from bauval.org + abscloud.org."""
    from ghosttraffic.browser.resource_blocker import AD_NETWORK_HOSTS
    assert "bauval.org" in AD_NETWORK_HOSTS
    assert "abscloud.org" in AD_NETWORK_HOSTS


def test_is_ad_network_matches_adsterra_serving_hosts():
    from ghosttraffic.browser.resource_blocker import _is_ad_network
    assert _is_ad_network("bauval.org") is True
    assert _is_ad_network("abscloud.org") is True
    # Must also match the exact URLs chef showed:
    # https://bauval.org/21/f565ff19ad5bc7ad0e5e3a888b9b9d7a
    # https://abscloud.org/1/822702b6f52fdb10ef4addcf38f98d0c
    # Subdomain patterns too (ad networks often use CDN subdomains)
    assert _is_ad_network("cdn.bauval.org") is True
    assert _is_ad_network("us.abscloud.org") is True
    # Negative: non-ad domains must still be classified as not ad
    assert _is_ad_network("cyberanowar.xyz") is False
    assert _is_ad_network("google.com") is False


def test_media_router_still_disabled():
    """We keep MediaRouter disabled — it's a Chrome feature not an ad API."""
    body = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "MediaRouter" in body
