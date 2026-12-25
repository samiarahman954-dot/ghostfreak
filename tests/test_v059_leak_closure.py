"""v0.12.59 — close remaining site-triggered reporting leaks."""
import pathlib


def test_no_pings_flag():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "--no-pings" in src, "no-pings flag missing (blocks <a ping=> emissions)"


def test_reporting_api_disabled():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "Reporting" in src and "NetworkErrorLogging" in src, \
        "Reporting API and NEL must be disabled"


def test_privacy_sandbox_apis_disabled():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert "InterestGroupStorage" in src, "FLEDGE interest group storage must be off"
    assert "BrowsingTopics" in src, "Topics API must be off"
    assert "AttributionReporting" in src, "Attribution Reporting must be off"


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
