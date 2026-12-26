"""v0.12.76 — gap closure final."""
import pathlib


def _src():
    return pathlib.Path(
        "src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")


def test_extension_fingerprint_simulation():
    s = _src()
    assert "_hasAdblock" in s
    assert "< 166" in s, "65% adblock distribution"
    assert "__gt_ubo__" in s
    assert "adsbygoogle" in s


def test_indexeddb_staleness_shim():
    s = _src()
    assert "indexedDB.open('__gt_history__'" in s


def test_cache_storage_shim():
    s = _src()
    assert "caches.keys = async function" in s
    assert "'workbox-precache-v2'" in s


def test_payment_request_shim():
    s = _src()
    assert "if (!window.PaymentRequest" in s
    assert "canMakePayment = async () => false" in s


def test_idle_detector_shim():
    s = _src()
    assert "if (!window.IdleDetector" in s
    assert "ID.requestPermission = async () => 'denied'" in s


def test_webotp_shim():
    s = _src()
    assert "OTPCredential" in s


def test_contact_picker_shim():
    s = _src()
    assert "navigator.contacts" in s
    assert "['name', 'email', 'tel']" in s


def test_niche_profile_module():
    from ghosttraffic.behavior.niche_profile import detect_niche, NicheBehavior
    # Finance niche recognized
    nb = detect_niche("https://cyberanowar.xyz/finance/vpn", "Best VPN for banking")
    assert nb.dwell_multiplier > 1.0
    assert nb.hover_frequency >= 0.30
    # News niche
    nb = detect_niche("https://news.example.com/politics", "Election Update")
    assert nb.dwell_multiplier < 1.0
    # Unknown → baseline
    nb = detect_niche("https://randomsite.com/page", "Hello")
    assert nb.dwell_multiplier == 1.0


def test_challenge_detect_patterns():
    from ghosttraffic.behavior.challenge_detect import (
        _CHALLENGE_URL_PATTERNS, _CHALLENGE_TEXT_PATTERNS
    )
    assert "challenges.cloudflare.com" in _CHALLENGE_URL_PATTERNS
    assert "geo.captcha-delivery.com" in _CHALLENGE_URL_PATTERNS
    assert "hcaptcha.com/captcha" in _CHALLENGE_URL_PATTERNS
    assert "checking your browser" in _CHALLENGE_TEXT_PATTERNS
    assert "verify you are a human" in _CHALLENGE_TEXT_PATTERNS


def test_runner_wires_challenge_detect():
    src = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.behavior.challenge_detect import" in src
    assert "detect_challenge(actor.page)" in src
    assert "outcome = \"challenge_block\"" in src
