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
# v0.12.108 — ASN-level burn. When too many IPs in the same ASN get
# flagged, mark the whole ASN cold. SmartProxy / IPRoyal rotate IPs
# within the same ASN pool constantly; burning just one IP still leaves
# chef cycling through the contaminated pool. ASN burn cuts the whole
# pool out for the window.
_burned_asns: "OrderedDict[str, dict]" = OrderedDict()
_ASN_IP_BURN_THRESHOLD = 5        # IPs in same ASN → burn the ASN
_ASN_BURN_TTL_DEFAULT = 86_400    # 24h


def _ttl() -> int:
    import os
    try:
        return int(os.environ.get("GT_IP_BURN_TTL", _BURN_TTL_SEC))
    except Exception:
        return _BURN_TTL_SEC


def mark_burned(ip: str, reason: str = "", source: str = "",
                asn: str | None = None) -> None:
    """Record an IP as burned. Called from block_detector on hit.

    v0.12.108 — if `asn` passed, also increments that ASN's burn
    counter; past _ASN_IP_BURN_THRESHOLD distinct burned IPs on the
    same ASN, the ASN itself is burned for 24h.
    """
    if not ip:
        return
    now = time.time()
    with _lock:
        _burned[ip] = {
            "ip": ip,
            "at": now,
            "expires_at": now + _ttl(),
            "reason": reason[:200],
            "source": source[:120],
            "asn": (asn or "")[:40],
        }
        _burned.move_to_end(ip)
        while len(_burned) > _MAX_BURNED:
            _burned.popitem(last=False)
        if asn:
            # count distinct burned IPs per ASN inside the window
            live_ips = {
                r["ip"] for r in _burned.values()
                if r.get("asn") == asn and r["expires_at"] > now
            }
            if len(live_ips) >= _ASN_IP_BURN_THRESHOLD:
                _burned_asns[asn] = {
                    "asn": asn,
                    "at": now,
                    "expires_at": now + _ASN_BURN_TTL_DEFAULT,
                    "trigger_ip_count": len(live_ips),
                }
                _burned_asns.move_to_end(asn)
                while len(_burned_asns) > _MAX_BURNED:
                    _burned_asns.popitem(last=False)


def is_burned(ip: str, asn: str | None = None) -> bool:
    """True when the IP is still inside its burn window, OR (v0.12.108)
    when the IP's ASN itself is burned."""
    now = time.time()
    with _lock:
        if asn:
            arec = _burned_asns.get(asn)
            if arec and arec["expires_at"] > now:
                return True
            elif arec:
                _burned_asns.pop(asn, None)
        if not ip:
            return False
        rec = _burned.get(ip)
        if not rec:
            return False
        if now > rec["expires_at"]:
            _burned.pop(ip, None)
            return False
        return True


def is_asn_burned(asn: str) -> bool:
    """True when the ASN was burned via mark_burned's threshold."""
    if not asn:
        return False
    now = time.time()
    with _lock:
        rec = _burned_asns.get(asn)
        if not rec:
            return False
        if now > rec["expires_at"]:
            _burned_asns.pop(asn, None)
            return False
        return True


def burned_asns_snapshot() -> list[dict]:
    now = time.time()
    with _lock:
        return [r for r in _burned_asns.values() if r["expires_at"] > now]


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
