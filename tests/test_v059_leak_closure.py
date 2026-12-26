"""v0.12.59 — close remaining site-triggered reporting leaks.

v0.12.99 UPDATE: the three tests below were REVERSED. Keeping those
features disabled was a privacy win on paper but broke ad delivery
on monetized sites (chef's cyberanowar.xyz showed empty Adsterra
slots). Ad networks feature-detect Privacy Sandbox APIs, Reporting
API, and <a ping=> — absent them, they refuse to serve. We now
LEAVE those enabled. The policy guard tests live in
tests/test_v099_ads_fix.py.
"""
import pathlib


def test_pings_enabled_for_ad_tracking():
    """<a ping=> must fire — ad networks use pings for click tracking.
    (Reversal of v59's --no-pings; see v0.12.99.)"""
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "--no-pings" not in src


def test_reporting_api_enabled_for_ads():
    """Reporting API + NEL must remain on — ad networks use them for
    anti-fraud telemetry. (Reversal of v59; see v0.12.99.)"""
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    # Must NOT be in a --disable-features= directive
    disables = [line for line in src.splitlines() if "--disable-features=" in line or '"' in line]
    joined = " ".join(disables)
    # String check: the comment may mention them but no actual flag
    base = src.split("CHROME_FLAGS_BASE")[1].split("# RAM-saver")[0]
    assert "NetworkErrorLogging" not in base, (
        "NEL must NOT be disabled — ad networks use it")
    # 'Reporting' may still appear in flag names like 'InterestFeedContent'
    # but not as the standalone 'Reporting,' token
    assert ",Reporting," not in base and '"Reporting"' not in base


def test_privacy_sandbox_apis_enabled_for_ads():
    """Privacy Sandbox APIs (Topics, Fledge, Attribution, InterestGroup)
    must remain on — Adsterra and AdSense feature-detect these.
    (Reversal of v59; see v0.12.99.)"""
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    base = src.split("CHROME_FLAGS_BASE")[1].split("# RAM-saver")[0]
    for feat in ("InterestGroupStorage", "BrowsingTopics",
                 "AttributionReporting", "FledgeInterestGroupAPI"):
        assert feat not in base, (
            f"{feat} is disabled in BASE flags — breaks ad delivery")


def test_media_router_disabled():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "MediaRouter" in src, \
        "Media Router (Cast) does mDNS discovery pings; must be off"


def test_safebrowsing_update_disabled():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "--safebrowsing-disable-auto-update" in src


def test_component_update_disabled():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "--disable-component-update" in src


def test_launcher_still_assembles():
    """Smoke — the flag string must be syntactically valid and launcher
    still resolves launch_args() without error."""
    from ghosttraffic.browser.launcher import launch_args, CHROME_FLAGS_BASE
    assert len(CHROME_FLAGS_BASE) > 10
    # No flag should contain line breaks
    for f in CHROME_FLAGS_BASE:
        assert "\n" not in f, f"flag has newline: {f!r}"


def test_webrtc_still_scrubbed():
    """Verify earlier WebRTC layers survive the v59 edits."""
    launcher = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    stealth = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # Chrome flag
    assert "disable_non_proxied_udp" in launcher
    # mDNS
    assert "WebRtcHideLocalIpsWithMdns" in launcher
    # JS strip of host candidates
    assert "typ host" in stealth
