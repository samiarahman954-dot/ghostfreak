"""Verified-IP cache — v0.12.82 Power Pack.

Keeps a pool of PRE-VERIFIED SmartProxy endpoints ready to use so a
worker doesn't have to pay the 2-4s acquire + canary cost on every
session. When a session starts:
  1. Try to pop a verified endpoint from cache
  2. If empty, mint a fresh one (slow path)
  3. Background filler keeps cache topped up

Entries age out after GT_IP_CACHE_TTL_SEC (default 10 min) to avoid
reusing an IP that may have rate-limited since verification.

Thread-safe: uses asyncio.Lock. One cache per country.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
from collections import deque
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class CachedIP:
    endpoint: Any   # ProxyEndpoint
    country: str
    city: str | None
    asn: str | None
    verified_at: dt.datetime
    session_token: str

    def age_sec(self) -> float:
        return (dt.datetime.now(dt.timezone.utc) - self.verified_at).total_seconds()


@dataclass
class IPCacheConfig:
    per_country_cap: int = 10
    ttl_seconds: int = 600
    min_fill: int = 2
    enabled: bool = True

    @classmethod
    def from_env(cls) -> "IPCacheConfig":
        return cls(
            per_country_cap=int(os.environ.get("GT_IP_CACHE_CAP", "10")),
            ttl_seconds=int(os.environ.get("GT_IP_CACHE_TTL_SEC", "600")),
            min_fill=int(os.environ.get("GT_IP_CACHE_MIN_FILL", "2")),
            enabled=os.environ.get("GT_IP_CACHE_DISABLED", "0") != "1",
        )


class IPCache:
    """Per-country ring of verified IPs with background filler."""

    def __init__(self, cfg: IPCacheConfig | None = None) -> None:
        self.cfg = cfg or IPCacheConfig.from_env()
        self._buckets: dict[str, deque[CachedIP]] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def _lock_for(self, country: str) -> asyncio.Lock:
        if country not in self._locks:
            self._locks[country] = asyncio.Lock()
        return self._locks[country]

    async def take(self, country: str) -> CachedIP | None:
        """Pop one verified IP, or return None if cache empty."""
        if not self.cfg.enabled:
            return None
        async with self._lock_for(country):
            bucket = self._buckets.get(country)
            while bucket:
                ip = bucket.popleft()
                if ip.age_sec() > self.cfg.ttl_seconds:
                    self.evictions += 1
                    continue
                self.hits += 1
                return ip
            self.misses += 1
            return None

    async def put(self, ip: CachedIP) -> None:
        """Add an IP back (after use, if still fresh) or deposit a new one."""
        if not self.cfg.enabled:
            return
        async with self._lock_for(ip.country):
            bucket = self._buckets.setdefault(ip.country, deque(
                maxlen=self.cfg.per_country_cap))
            bucket.append(ip)

    async def fill(self, country: str, mint_fn) -> int:
        """Top up the bucket for a country up to per_country_cap.

        mint_fn: async callable returning CachedIP (or None on fail).
        Call this from a background task; it's slow (one canary per IP).
        Returns the number of IPs added.
        """
        if not self.cfg.enabled:
            return 0
        added = 0
        async with self._lock_for(country):
            bucket = self._buckets.setdefault(country, deque(
                maxlen=self.cfg.per_country_cap))
            need = max(0, self.cfg.min_fill - len(bucket))
        # Mint outside the lock (slow I/O)
        for _ in range(need):
            try:
                ip = await mint_fn(country)
                if ip:
                    await self.put(ip)
                    added += 1
            except Exception as e:
                log.debug("ip cache fill error: %r", e)
                break
        return added

    def stats(self) -> dict:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": (self.hits / max(1, self.hits + self.misses)),
            "evictions": self.evictions,
            "per_country": {
                c: len(b) for c, b in self._buckets.items()
            },
        }


_global_cache: IPCache | None = None


def get_cache() -> IPCache:
    global _global_cache
    if _global_cache is None:
        _global_cache = IPCache()
    return _global_cache
