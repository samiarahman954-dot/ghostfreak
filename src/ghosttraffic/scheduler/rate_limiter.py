"""Per-target-domain token bucket.

Multiple campaigns may point to the same website (eg several articles on
compareloom.com). Without a per-domain cap they can collectively hammer
one host and look bot-like. This limiter tracks requests per hostname
and sleeps the worker when the per-domain budget is spent.

Default: 60 requests per minute per hostname. Override per host via
GT_RATE_LIMIT_<HOST>=<rpm>."""
from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from threading import Lock
from urllib.parse import urlparse


_DEFAULT_RPM = int(os.environ.get("GT_DEFAULT_DOMAIN_RPM", "60"))


class DomainRateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _limit_for(self, host: str) -> int:
        key = "GT_RATE_LIMIT_" + host.upper().replace(".", "_")
        v = os.environ.get(key)
        if v and v.isdigit():
            return int(v)
        return _DEFAULT_RPM

    async def acquire(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        if not host:
            return
        limit = self._limit_for(host)
        while True:
            with self._lock:
                now = time.time()
                q = self._buckets.setdefault(host, deque())
                # Evict entries older than 60 seconds
                while q and now - q[0] > 60:
                    q.popleft()
                if len(q) < limit:
                    q.append(now)
                    return
                wait = 60 - (now - q[0])
            await asyncio.sleep(max(wait, 0.5))

    def snapshot(self) -> dict[str, dict]:
        """For the UI: current per-domain state."""
        now = time.time()
        with self._lock:
            out: dict[str, dict] = {}
            for host, q in self._buckets.items():
                active = sum(1 for t in q if now - t <= 60)
                out[host] = {"requests_last_60s": active,
                             "limit_per_minute": self._limit_for(host)}
            return out


rate_limiter = DomainRateLimiter()
