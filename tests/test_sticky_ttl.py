"""Regression: SmartProxy sticky TTL is >= 30 min so the same visit
doesn't swap IP mid-flight (classic proxy-swap detection signal).
Without a longer sticky window, residential IPs rotate after 2-3 min
of TCP idle even inside the "life=X" window chef pays for."""
from ghosttraffic.proxies.router import ProxyRouter


def test_default_ttl_at_least_30_min():
    """ProxyRouter.acquire default ttl should be at least 1800 s."""
    import inspect
    src = inspect.getsource(ProxyRouter.acquire)
    # Default line: "ttl = ttl_seconds or 1800" (or higher).
    assert "or 600" not in src, (
        "Router still defaults to 600s sticky — raise to 1800s+ "
        "to stop mid-visit IP swaps."
    )
    assert "1800" in src or "3600" in src, (
        "Router default ttl must be 1800s (30 min) or 3600s (60 min)."
    )
