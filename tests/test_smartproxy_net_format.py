"""Regression: SmartProxy auth matches smartproxy.net Proxy Generator."""
import os


def test_mint_produces_smartproxy_net_format(monkeypatch):
    monkeypatch.setenv("SMARTPROXY_USERNAME", "smart-ahpollob")
    monkeypatch.setenv("SMARTPROXY_PASSWORD", "W5creative")
    from ghosttraffic.proxies.smartproxy import SmartProxyProvider
    p = SmartProxyProvider()
    ep = p.mint("US", session_token="CA65J2ZuGj", ttl_seconds=900)
    # Dashboard-shown format:
    #   smart-ahpollob_area-US_session-CA65J2ZuGj_life-15
    assert ep.username == "smart-ahpollob_area-US_session-CA65J2ZuGj_life-15"
    assert ep.password == "W5creative"
    # Default host/port should be the .net variant
    assert ep.host.endswith(".smartproxy.net"), ep.host
    assert ep.port == 3120, ep.port


def test_env_override(monkeypatch):
    monkeypatch.setenv("SMARTPROXY_USERNAME", "smart-ahpollob")
    monkeypatch.setenv("SMARTPROXY_PASSWORD", "W5creative")
    monkeypatch.setenv("SMARTPROXY_HOST", "eu.smartproxy.net")
    monkeypatch.setenv("SMARTPROXY_PORT", "4444")
    from ghosttraffic.proxies.smartproxy import SmartProxyProvider
    p = SmartProxyProvider()
    ep = p.mint("US", session_token="xyz")
    assert ep.host == "eu.smartproxy.net"
    assert ep.port == 4444
