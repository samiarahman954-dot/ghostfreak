"""v0.12.77 — clock skew per profile."""
import pathlib


def test_clock_skew_installed():
    """v0.12.84: skew via Object.defineProperty(Date, 'now', ...)
    instead of Date.now = fn — safer against site code."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtClockOffsetMs" in src
    assert "Object.defineProperty(Date, 'now'" in src or \
           'Object.defineProperty(Date, "now"' in src or \
           "Date.now = function" in src
    assert "'timeOrigin'" in src or '"timeOrigin"' in src


def test_clock_skew_range():
    """Offset must be within ±8s to look realistic."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "- 0.5) * 16000" in src, \
        "±8s = 16s window centered at zero"


def test_clock_skew_uses_seed_hash():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "(FP && FP.seed_hash) || 0" in src, "must use profile seed"
    # Must XOR with constant to decorrelate from other seed uses
    assert "0x5a5a5a5a" in src


def test_no_date_proxy_v084():
    """v0.12.84: Date proxy removed — breaks React/Next.js (imdb.com).
    Only Date.now and performance.timeOrigin are skewed now."""
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "new Proxy(_OrigDate" not in src, \
        "Date proxy must stay removed — it crashes modern sites"
    assert "window.Date = PatchedDate" not in src


def test_timeorigin_consistent():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "Performance.prototype, 'timeOrigin'" in src
