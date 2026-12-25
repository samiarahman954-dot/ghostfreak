"""v0.12.54 — Dashboard observability tiles + QUIC disable."""
import pathlib


def test_api_ts_exposes_observability_trio():
    src = pathlib.Path("ui/renderer/api.ts").read_text(encoding="utf-8")
    assert "proxyUsage:" in src
    assert "stealthStatus:" in src
    assert "sessionsLive:" in src


def test_dashboard_renders_proxy_usage_tile():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    assert "Proxy GB this month" in src
    assert "api.proxyUsage" in src or "setProxy(await api.proxyUsage" in src


def test_dashboard_renders_stealth_tile():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    assert "Stealth coverage" in src
    assert "required_active" in src
    assert "coverage_pct" in src


def test_dashboard_renders_live_sessions_tile():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    assert "Live sessions" in src
    assert "current_step" in src
    assert "elapsed_s" in src


def test_dashboard_warns_on_proxy_quota():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    # Must change color at 80% and 90%
    assert "text-warning" in src and "text-danger" in src
    assert ">= 90" in src


def test_quic_disabled():
    from ghosttraffic.browser.launcher import CHROME_FLAGS_BASE
    assert "--disable-quic" in CHROME_FLAGS_BASE, (
        "QUIC must be disabled so HTTP/3 doesn't bypass the proxy and "
        "leak the real IP"
    )
