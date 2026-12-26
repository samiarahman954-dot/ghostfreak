"""v0.12.77 — clock skew per profile."""
import pathlib


def test_clock_skew_installed():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "_gtClockOffsetMs" in src
    assert "Date.now = function" in src
    assert "performance.timeOrigin" in src.replace(" ", "").replace("'timeOrigin'", "performance.timeOrigin").replace("\"timeOrigin\"", "performance.timeOrigin")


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


def test_new_date_without_args_skewed():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "PatchedDate" in src
    assert "if (args.length === 0)" in src


def test_timeorigin_consistent():
    src = pathlib.Path("src/ghosttraffic/browser/stealth.py").read_text(encoding="utf-8")
    assert "Performance.prototype, 'timeOrigin'" in src
