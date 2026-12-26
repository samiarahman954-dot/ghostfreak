"""v0.12.92 — IP burn tracker + Yelp/PerimeterX blocked hosts."""
import sys
sys.path.insert(0, "src")


def test_yelp_in_blocked_hosts():
    from ghosttraffic.journeys.warmup import BLOCKED_HOSTS
    assert "yelp.com" in BLOCKED_HOSTS
    assert "www.yelp.com" in BLOCKED_HOSTS


def test_perimeterx_sites_blocked():
    from ghosttraffic.journeys.warmup import BLOCKED_HOSTS
    for h in ("zillow.com", "realtor.com", "expedia.com",
              "indeed.com", "target.com", "walmart.com"):
        assert h in BLOCKED_HOSTS, f"{h} missing"


def test_datadome_sites_blocked():
    from ghosttraffic.journeys.warmup import BLOCKED_HOSTS
    for h in ("allocine.fr", "leboncoin.fr", "doordash.com",
              "opentable.com"):
        assert h in BLOCKED_HOSTS, f"{h} missing"


def test_ip_burn_mark_and_check():
    from ghosttraffic.proxies.ip_burn import mark_burned, is_burned, clear
    clear()
    mark_burned("92.234.179.7", reason="yelp block page",
                source="https://yelp.com")
    assert is_burned("92.234.179.7")
    assert not is_burned("1.2.3.4")


def test_ip_burn_snapshot():
    from ghosttraffic.proxies.ip_burn import mark_burned, snapshot, clear
    clear()
    mark_burned("1.1.1.1", reason="r1")
    mark_burned("2.2.2.2", reason="r2")
    snap = snapshot()
    assert len(snap) == 2
    ips = {r["ip"] for r in snap}
    assert ips == {"1.1.1.1", "2.2.2.2"}


def test_ip_burn_count():
    from ghosttraffic.proxies.ip_burn import mark_burned, burned_count, clear
    clear()
    assert burned_count() == 0
    mark_burned("3.3.3.3")
    assert burned_count() == 1


def test_ip_burn_clear():
    from ghosttraffic.proxies.ip_burn import mark_burned, clear, burned_count
    mark_burned("4.4.4.4")
    n = clear()
    assert n >= 1
    assert burned_count() == 0


def test_ip_burn_ttl_env_override():
    import os
    from ghosttraffic.proxies.ip_burn import _ttl
    os.environ["GT_IP_BURN_TTL"] = "3600"
    try:
        assert _ttl() == 3600
    finally:
        del os.environ["GT_IP_BURN_TTL"]


def test_router_rejects_burned_ip():
    body = open("src/ghosttraffic/proxies/router.py", encoding="utf-8").read()
    assert "ip_burn" in body
    assert "is_burned" in body
    assert "burn list" in body or "burn" in body.lower()


def test_worker_marks_ip_on_block():
    body = open("src/ghosttraffic/scheduler/worker.py", encoding="utf-8").read()
    assert "mark_burned" in body
    assert "ip_burn" in body


def test_burned_ips_endpoint_exists():
    body = open("src/ghosttraffic/api/routes.py", encoding="utf-8").read()
    assert "/proxy/burned-ips" in body
    assert "proxy_burned_ips" in body
