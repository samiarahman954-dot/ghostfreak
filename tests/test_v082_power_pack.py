"""v0.12.82 Power Pack — scale upgrades."""
import asyncio
import datetime as dt
import pathlib


def test_adaptive_scaler_module():
    p = pathlib.Path("src/ghosttraffic/scheduler/adaptive_scaler.py")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "class AdaptiveScaler" in body
    assert "ScalerConfig" in body
    assert "scale_up_streak" in body
    assert "scale_down_streak" in body


def test_adaptive_scaler_wired_into_pool():
    body = pathlib.Path("src/ghosttraffic/scheduler/pool.py").read_text(encoding="utf-8")
    assert "AdaptiveScaler" in body
    assert "self._scaler" in body


def test_ip_cache_module():
    p = pathlib.Path("src/ghosttraffic/proxies/ip_cache.py")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "class IPCache" in body
    assert "class CachedIP" in body
    assert "class IPCacheConfig" in body
    assert "get_cache" in body


def test_ip_cache_take_returns_none_when_empty():
    from ghosttraffic.proxies.ip_cache import IPCache
    cache = IPCache()
    r = asyncio.run(cache.take("US"))
    assert r is None
    stats = cache.stats()
    assert stats["misses"] >= 1


def test_ip_cache_evicts_stale():
    from ghosttraffic.proxies.ip_cache import IPCache, CachedIP, IPCacheConfig
    from types import SimpleNamespace
    cache = IPCache(IPCacheConfig(ttl_seconds=1))
    old = CachedIP(
        endpoint=SimpleNamespace(url="http://x"),
        country="US", city="NY", asn="AS1",
        verified_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=300),
        session_token="abc123",
    )
    asyncio.run(cache.put(old))
    r = asyncio.run(cache.take("US"))
    assert r is None  # evicted as stale
    assert cache.evictions >= 1


def test_preflight_module():
    p = pathlib.Path("src/ghosttraffic/scheduler/preflight.py")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "def preflight" in body
    assert "campaign_missing" in body
    assert "challenge_storm" in body
    assert "daily_cap_hit" in body


def test_preflight_wired_into_worker():
    body = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "from ghosttraffic.scheduler.preflight import preflight" in body
    assert "preflight(job.campaign_id)" in body


def test_power_stats_route():
    body = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert "/power/stats" in body
    assert "def power_stats" in body


def test_preflight_rejects_missing_campaign():
    from ghosttraffic.scheduler.preflight import preflight
    result = preflight("nonexistent-campaign-xyz")
    assert result is not None
    reason, hint = result
    assert reason == "campaign_missing"
