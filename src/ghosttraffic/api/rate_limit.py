"""Lightweight in-process rate limiter — v0.12.57.

Guards sensitive routes (/scheduler/start, /scheduler/stop, /presets/apply,
/profiles/generate) from accidental spam by any process on chef's machine.
Localhost is already a tight boundary, but a runaway tool or script
hammering /scheduler/start could churn the worker pool. Belt + braces.

Pure-Python token bucket per route+client. No external dependency.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from fastapi import HTTPException, Request


class _Bucket:
    __slots__ = ("hits", "lock")

    def __init__(self) -> None:
        self.hits: deque[float] = deque()
        self.lock = threading.Lock()


_buckets: dict[tuple[str, str], _Bucket] = {}
_global_lock = threading.Lock()
# v0.12.107 — GC state so an unbounded _buckets dict can't balloon when
# this runs behind a proxy (client.host varies) or across many route
# keys. Runs opportunistically inside _dep so there's no thread needed.
_last_gc_at: float = 0.0
_GC_INTERVAL_S = 60.0
# Cap the total bucket count as a belt-and-braces hard stop.
_BUCKETS_HARD_CAP = 10_000


def _gc_buckets(now: float, window_s: int) -> None:
    """Drop buckets whose hits all expired more than `window_s` ago, and
    enforce the hard cap by evicting oldest-first. Caller holds nothing.
    """
    global _last_gc_at
    if now - _last_gc_at < _GC_INTERVAL_S and len(_buckets) < _BUCKETS_HARD_CAP:
        return
    with _global_lock:
        if now - _last_gc_at < _GC_INTERVAL_S and len(_buckets) < _BUCKETS_HARD_CAP:
            return
        dead: list[tuple[str, str]] = []
        for k, b in _buckets.items():
            with b.lock:
                while b.hits and b.hits[0] < now - window_s:
                    b.hits.popleft()
                if not b.hits:
                    dead.append(k)
        for k in dead:
            _buckets.pop(k, None)
        # Hard cap fallback: evict buckets with the oldest leading hit.
        if len(_buckets) >= _BUCKETS_HARD_CAP:
            ordered = sorted(
                _buckets.items(),
                key=lambda kv: (kv[1].hits[0] if kv[1].hits else 0.0),
            )
            for k, _ in ordered[: len(_buckets) - _BUCKETS_HARD_CAP // 2]:
                _buckets.pop(k, None)
        _last_gc_at = now


def rate_limit(route_key: str, *, max_calls: int, window_s: int):
    """FastAPI dependency factory. Allow at most `max_calls` within
    `window_s` seconds per (route_key, client_ip). Raises 429 on excess.

    Usage: @router.post(..., dependencies=[Depends(rate_limit("start", 10, 60))])
    """
    def _dep(request: Request) -> None:
        # v0.12.107 — key by a stable per-caller fingerprint so a
        # request with request.client is None doesn't share one global
        # "unknown" bucket with every other such request. Fall back to
        # a UA hash when client.host is missing.
        if request.client and request.client.host:
            client = request.client.host
        else:
            ua = request.headers.get("user-agent", "")
            peer = request.headers.get("x-forwarded-for", "")
            import hashlib
            client = "anon:" + hashlib.sha256(
                (ua + "|" + peer).encode()
            ).hexdigest()[:16]
        key = (route_key, client)
        now = time.time()
        _gc_buckets(now, window_s)
        with _global_lock:
            b = _buckets.get(key)
            if b is None:
                b = _Bucket()
                _buckets[key] = b
        with b.lock:
            # drop stale timestamps
            while b.hits and b.hits[0] < now - window_s:
                b.hits.popleft()
            if len(b.hits) >= max_calls:
                retry_after = int(window_s - (now - b.hits[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail=(f"rate limit: max {max_calls} calls / "
                            f"{window_s}s on {route_key}"),
                    headers={"Retry-After": str(retry_after)},
                )
            b.hits.append(now)
    return _dep


def _reset_for_tests() -> None:
    """Testing helper — clear all buckets."""
    global _last_gc_at
    with _global_lock:
        _buckets.clear()
        _last_gc_at = 0.0
