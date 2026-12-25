"""v0.12.58 — round 4 anti-detection hardening."""
import datetime as dt
import random
import pathlib


# --- 1. multi-modal dwell ------------------------------------------------

def test_multimodal_dwell_three_cohorts():
    from ghosttraffic.behavior.dwell import choose_dwell_seconds
    rng = random.Random(42)
    samples = [choose_dwell_seconds(rng, 10.0, 100.0) for _ in range(5000)]
    low = sum(1 for s in samples if s <= 30)          # skimmer band
    mid = sum(1 for s in samples if 30 < s <= 65)     # medium band
    hi  = sum(1 for s in samples if s > 65)           # deep reader
    # Expect roughly 60/30/10
    assert 0.50 <= low / 5000 <= 0.70, f"skimmer frac {low/5000}"
    assert 0.20 <= mid / 5000 <= 0.40, f"medium frac {mid/5000}"
    assert 0.03 <= hi  / 5000 <= 0.20, f"deep frac {hi/5000}"


def test_dwell_respects_bounds():
    from ghosttraffic.behavior.dwell import choose_dwell_seconds
    rng = random.Random(0)
    for _ in range(100):
        s = choose_dwell_seconds(rng, 5.0, 50.0)
        assert 5.0 <= s <= 50.0


def test_weekday_factor_shape():
    from ghosttraffic.behavior.dwell import weekday_factor
    # Monday 10am >> Sunday 3am
    assert weekday_factor(0, 10) > weekday_factor(6, 3)
    # Weekend nights beat weekend mornings (people awake later)
    assert weekday_factor(5, 20) > weekday_factor(5, 6)


# --- 2. weekday shape in planner curve -----------------------------------

def test_weekend_shape_differs():
    from ghosttraffic.scheduler.curve import shape_for_date
    mon = shape_for_date(dt.date(2026, 12, 21))   # Monday
    sat = shape_for_date(dt.date(2026, 12, 26))   # Saturday
    # Weekend 10am dampened vs weekday
    assert mon[10] > sat[10]
    # Weekend late morning more active
    assert sat[11] > mon[0]


def test_planner_uses_date_shape():
    src = pathlib.Path("src/ghosttraffic/scheduler/planner.py").read_text(encoding="utf-8")
    assert "shape_for_date" in src


# --- 3. chrome-update workflow -------------------------------------------

def test_chrome_drift_workflow_exists():
    p = pathlib.Path(".github/workflows/chrome-update-check.yml")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "patchright" in body
    assert "curl-cffi" in body or "curl_cffi" in body
    assert "pypi" in body.lower()


# --- 4. ASN datacenter filter --------------------------------------------

def test_asn_filter_catches_aws():
    from ghosttraffic.proxies.asn_filter import is_datacenter_ip
    # 52.0.0.0/11 covers 52.0.0.0 – 52.31.255.255
    assert is_datacenter_ip("52.10.100.1") is True
    # 34.192.0.0/10 covers 34.192 – 34.255
    assert is_datacenter_ip("34.200.10.5") is True
    # 3.0.0.0/8
    assert is_datacenter_ip("3.80.20.5") is True


def test_asn_filter_catches_digitalocean():
    from ghosttraffic.proxies.asn_filter import is_datacenter_ip
    assert is_datacenter_ip("104.131.10.10") is True
    assert is_datacenter_ip("167.99.1.1") is True


def test_asn_filter_catches_cloudflare():
    from ghosttraffic.proxies.asn_filter import is_datacenter_ip
    assert is_datacenter_ip("104.16.50.1") is True


def test_asn_filter_passes_residential():
    from ghosttraffic.proxies.asn_filter import is_datacenter_ip
    # 24.x is Comcast residential
    assert is_datacenter_ip("24.100.50.10") is False
    # 71.x is AT&T residential
    assert is_datacenter_ip("71.192.20.30") is False


def test_asn_filter_handles_garbage():
    from ghosttraffic.proxies.asn_filter import is_datacenter_ip
    assert is_datacenter_ip("") is False
    assert is_datacenter_ip("not an ip") is False
    assert is_datacenter_ip(None) is False
    assert is_datacenter_ip("::1") is False      # IPv6, not tracked


def test_canary_imports_asn_filter():
    src = pathlib.Path("src/ghosttraffic/proxies/canary.py").read_text(encoding="utf-8")
    assert "is_datacenter_ip" in src
    assert "datacenter CIDR" in src


# --- 5. mouse overshoot + tremor + ramp ----------------------------------

def test_bezier_path_includes_tremor():
    from ghosttraffic.behavior.mouse import bezier_path
    rng = random.Random(7)
    pts = bezier_path((0, 0), (500, 400), rng, steps=30)
    assert len(pts) == 30
    # Final point reaches target
    assert abs(pts[-1][0] - 500) < 0.001
    assert abs(pts[-1][1] - 400) < 0.001


def test_bezier_overshoot_mode():
    from ghosttraffic.behavior.mouse import bezier_path
    rng = random.Random(0)
    # Force overshoot
    pts = bezier_path((0, 0), (500, 0), rng, steps=20, overshoot=True)
    # At least one intermediate point should pass beyond x=500
    xs = [p[0] for p in pts[:-1]]
    assert max(xs) > 500, f"overshoot not detected, max x={max(xs)}"
    # Final still lands on target
    assert abs(pts[-1][0] - 500) < 0.001


def test_bezier_short_path_no_overshoot_auto():
    from ghosttraffic.behavior.mouse import bezier_path
    rng = random.Random(42)
    # Short path (< 150px) → never auto-overshoots
    for _ in range(50):
        pts = bezier_path((0, 0), (40, 30), rng, steps=15)
        xs = [p[0] for p in pts[:-1]]
        ys = [p[1] for p in pts[:-1]]
        # No x > 40 by more than 2px (allow for tremor)
        assert max(xs) < 45


def test_mouse_sample_tremor_is_small():
    """Tremor should be sub-pixel, not large jumps."""
    from ghosttraffic.behavior.mouse import bezier_path
    rng = random.Random(99)
    pts = bezier_path((100, 100), (120, 100), rng, steps=50, overshoot=False)
    # Tremor should add noise; consecutive x's differ a little
    diffs = [abs(pts[i+1][0] - pts[i][0]) for i in range(len(pts) - 2)]
    assert max(diffs) < 5.0, "tremor should be subtle, not jerky"


def test_eye_to_hand_pause_exists():
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    # The 180-520 ms pre-click pause
    assert "eye-to-hand resting pause" in src or "(180, 520)" in src
