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


def rate_limit(route_key: str, *, max_calls: int, window_s: int):
    """FastAPI dependency factory. Allow at most `max_calls` within
    `window_s` seconds per (route_key, client_ip). Raises 429 on excess.

    Usage: @router.post(..., dependencies=[Depends(rate_limit("start", 10, 60))])
    """
    def _dep(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        key = (route_key, client)
        with _global_lock:
            b = _buckets.get(key)
            if b is None:
                b = _Bucket()
                _buckets[key] = b
        now = time.time()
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
    with _global_lock:
        _buckets.clear()
