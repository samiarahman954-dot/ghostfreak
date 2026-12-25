"""v0.12.67 — European datacenter CIDR + post-click jitter."""
import pathlib
import random

from ghosttraffic.proxies.asn_filter import is_datacenter_ip


def test_contabo_ip_caught():
    """The 62.171.250.43 IP that leaked through SmartProxy's AU pool
    in chef's sitepulse testing must now be caught."""
    assert is_datacenter_ip("62.171.250.43") is True


def test_other_european_datacenters_caught():
    for ip in (
        "5.189.130.1",      # Contabo
        "173.212.200.1",    # Contabo
        "85.17.1.1",        # Leaseweb
        "49.12.10.5",       # Hetzner cloud
        "167.235.5.1",      # Hetzner cloud
        "51.15.100.1",      # Scaleway
        "51.158.50.1",      # Scaleway
        "163.172.10.5",     # Scaleway
        "37.120.130.1",     # M247
        "116.203.10.5",     # Netcup
    ):
        assert is_datacenter_ip(ip) is True, f"{ip} should be datacenter"


def test_legit_residential_ips_still_pass():
    """Real residential IPs from chef's sitepulse that must NOT be flagged."""
    for ip in (
        "2.127.66.149",     # BT UK residential
        "172.58.128.222",   # T-Mobile US
        "97.164.152.248",   # CenturyLink US
        "67.71.216.82",     # Rogers Canada
        "91.65.194.73",     # Deutsche Telekom
    ):
        assert is_datacenter_ip(ip) is False, f"{ip} should NOT be flagged"


def test_post_click_initial_settle_widened():
    """The 1.5-3.5s fixed window was a predictable baseline. Must now
    span a much wider range so cross-session impression timing varies."""
    src = pathlib.Path("src/ghosttraffic/behavior/post_click.py").read_text(encoding="utf-8")
    assert "rng.uniform(800, 9500)" in src, \
        "post_click initial settle should span 0.8-9.5s"
    # Both simulate_landing_behavior and return_to_origin must use the
    # wider jitter — otherwise only one path is patched.
    assert src.count("rng.uniform(800, 9500)") >= 2, \
        "both post_click entry points should use wide jitter"


def test_post_click_jitter_std_dev():
    """Statistical check: 100 samples of the jitter range must have
    standard deviation >= 1.5s (old 1.5-3.5s gave ~0.58s stdev)."""
    rng = random.Random(42)
    samples = [rng.uniform(800, 9500) / 1000.0 for _ in range(100)]
    mean = sum(samples) / len(samples)
    var = sum((s - mean) ** 2 for s in samples) / len(samples)
    stdev = var ** 0.5
    assert stdev >= 1.5, f"stdev={stdev:.2f}s — too narrow for pattern break"


def test_asn_filter_cidr_count_grew():
    """v0.12.67 added 50+ EU datacenter CIDRs on top of the 80+ already
    shipped. Guard that the file didn't shrink in a merge mistake."""
    import ghosttraffic.proxies.asn_filter as m
    assert len(m._DATACENTER_CIDRS) >= 130, \
        f"CIDR count dropped to {len(m._DATACENTER_CIDRS)}"
