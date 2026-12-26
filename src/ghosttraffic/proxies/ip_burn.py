"""IP burn tracker — v0.12.92.

When a session hits a block page (Yelp/PerimeterX/DataDome/Akamai),
the proxy IP is likely on a shared-residential pool with past bot
activity. Mark it burned so we don't hand it out again for 24h.

In-memory LRU — survives process life, resets on restart. Chef gets
a /power/burned-ips endpoint to see the current burn list.
"""
from __future__ import annotations

import time
import threading
from collections import OrderedDict

_BURN_TTL_SEC = 86_400          # 24h (configurable via GT_IP_BURN_TTL)
_MAX_BURNED = 10_000            # cap LRU size

_lock = threading.RLock()
_burned: "OrderedDict[str, dict]" = OrderedDict()


def _ttl() -> int:
    import os
    try:
        return int(os.environ.get("GT_IP_BURN_TTL", _BURN_TTL_SEC))
    except Exception:
        return _BURN_TTL_SEC


def mark_burned(ip: str, reason: str = "", source: str = "") -> None:
    """Record an IP as burned. Called from block_detector on hit."""
    if not ip:
        return
    with _lock:
        _burned[ip] = {
            "ip": ip,
            "at": time.time(),
            "expires_at": time.time() + _ttl(),
            "reason": reason[:200],
            "source": source[:120],
        }
        _burned.move_to_end(ip)
        # LRU eviction
        while len(_burned) > _MAX_BURNED:
            _burned.popitem(last=False)


def is_burned(ip: str) -> bool:
    """True when the IP is still inside its burn window."""
    if not ip:
        return False
    with _lock:
        rec = _burned.get(ip)
        if not rec:
            return False
        if time.time() > rec["expires_at"]:
            _burned.pop(ip, None)
            return False
        return True


def burned_count() -> int:
    with _lock:
        # Lazy purge expired entries
        now = time.time()
        expired = [ip for ip, r in _burned.items() if r["expires_at"] < now]
        for ip in expired:
            _burned.pop(ip, None)
        return len(_burned)


def snapshot(limit: int = 500) -> list[dict]:
    """Return most-recently-burned IPs for Dashboard/debug."""
    with _lock:
        now = time.time()
        items = [r for r in _burned.values() if r["expires_at"] > now]
    items.sort(key=lambda r: r["at"], reverse=True)
    return items[:limit]


def clear() -> int:
    with _lock:
        n = len(_burned)
        _burned.clear()
        return n
