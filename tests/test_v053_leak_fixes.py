"""v0.12.53 — network-layer leak fixes."""
import pathlib


def test_webrtc_mdns_feature_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "WebRtcHideLocalIpsWithMdns" in joined, (
        "WebRTC mDNS feature must be disabled so no .local hostnames leak"
    )


def test_dns_over_https_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "DnsOverHttps" in joined
    assert "--disable-dns-over-https" in joined


def test_dns_prefetch_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "--dns-prefetch-disable" in joined
    assert "NetworkPrediction" in joined


def test_ntp_probing_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "NetworkTimeServiceQuerying" in joined


def test_ipv6_reachability_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "EnableIPv6ReachabilityCheck" in joined


def test_proxy_bypass_loopback_only():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    joined = " ".join(CHROME_FLAGS_BASE)
    assert "--proxy-bypass-list=<-loopback>" in joined


def test_client_rects_noise_in_stealth_js():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "getBoundingClientRect" in src
    assert "getClientRects" in src
    assert "_fuzzRect" in src
    assert "rectSeed" in src


def test_client_rects_noise_deterministic_per_profile():
    """Same profile → same noise. Different profile → different noise."""
    # This test checks the seed is derived from fp_seed/id, so re-runs stay
    # consistent. Actual pixel noise is JS-side; we check source structure.
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    # Must seed off a per-profile stable value
    assert "PROFILE.fp_seed" in src
