"""v0.12.88 — pre-flight trust signal hardening tests."""
import pathlib


def test_reputation_detects_known_datacenter_asn():
    from ghosttraffic.proxies.reputation import is_datacenter_asn
    assert is_datacenter_asn(16509)      # AWS
    assert is_datacenter_asn(15169)      # Google Cloud
    assert is_datacenter_asn(24940)      # Hetzner
    assert is_datacenter_asn(14061)      # DigitalOcean
    assert is_datacenter_asn(9009)       # M247 VPN


def test_reputation_passes_residential_asn():
    from ghosttraffic.proxies.reputation import is_datacenter_asn
    # Real residential ASNs
    assert not is_datacenter_asn(7922)   # Comcast
    assert not is_datacenter_asn(7018)   # AT&T
    assert not is_datacenter_asn(15212)  # C Spire (chef's actual IP)


def test_reputation_detects_hosting_keyword_in_isp():
    from ghosttraffic.proxies.reputation import is_datacenter_asn
    assert is_datacenter_asn(None, "Amazon.com, Inc.")
    assert is_datacenter_asn(None, "Google Cloud EMEA Limited")
    assert is_datacenter_asn(None, "Hetzner Online GmbH")
    assert is_datacenter_asn(None, "DigitalOcean Datacenter")
    assert is_datacenter_asn(None, "OVH Hosting")
    # "Google" alone would be ambiguous (Google Fiber = residential) —
    # we only match "google cloud"


def test_reputation_passes_residential_isp():
    from ghosttraffic.proxies.reputation import is_datacenter_asn
    assert not is_datacenter_asn(None, "Comcast Cable Communications")
    assert not is_datacenter_asn(None, "Verizon FiOS")
    assert not is_datacenter_asn(None, "British Telecom")
    assert not is_datacenter_asn(None, "C Spire Wireless")


def test_classify_returns_string():
    from ghosttraffic.proxies.reputation import classify
    assert classify(16509) == "datacenter"
    assert classify(7922) == "residential"


def test_coherence_us_profile_ok():
    from ghosttraffic.behavior.coherence import check
    r = check(ip_country="US", profile_timezone="America/New_York",
              profile_languages=["en-US"])
    assert r.ok
    assert r.issues == []


def test_coherence_detects_tz_mismatch():
    from ghosttraffic.behavior.coherence import check
    # US IP but Berlin timezone = clear bot signal
    r = check(ip_country="US", profile_timezone="Europe/Berlin",
              profile_languages=["en-US"])
    assert not r.ok
    assert any("timezone" in i for i in r.issues)


def test_coherence_detects_language_mismatch():
    from ghosttraffic.behavior.coherence import check
    # DE IP but Korean language
    r = check(ip_country="DE", profile_timezone="Europe/Berlin",
              profile_languages=["ko-KR"])
    assert not r.ok
    assert any("language" in i for i in r.issues)


def test_coherence_allows_multi_lang_countries():
    from ghosttraffic.behavior.coherence import check
    # Canada allows fr-CA
    r = check(ip_country="CA", profile_timezone="America/Toronto",
              profile_languages=["fr-CA"])
    assert r.ok
    # Switzerland allows de, fr, it
    r = check(ip_country="CH", profile_timezone="Europe/Zurich",
              profile_languages=["de-CH"])
    assert r.ok


def test_router_wires_reputation_check():
    body = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.proxies.reputation import is_datacenter_asn" in body
    # Must reject when ASN flagged
    assert "reputation reject" in body.lower()


def test_trust_warmup_module_exists():
    from ghosttraffic.journeys.trust_warmup import warm_trust, \
        _GOOGLE_HOST_BY_COUNTRY
    assert callable(warm_trust)
    assert "US" in _GOOGLE_HOST_BY_COUNTRY
    assert _GOOGLE_HOST_BY_COUNTRY["US"] == "www.google.com"
    assert _GOOGLE_HOST_BY_COUNTRY["GB"] == "www.google.co.uk"


def test_runner_wires_trust_warmup():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.journeys.trust_warmup import warm_trust" in body
    assert "GT_TRUST_WARMUP" in body
    # Must run BEFORE entry steps
    run_body = body.split("async def run(self")[1]
    assert run_body.find("warm_trust") < run_body.find("for step in plan.steps")
