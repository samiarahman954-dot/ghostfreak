from __future__ import annotations

import datetime as dt
import logging
import os
from typing import Any

import httpx

from ghosttraffic.metrics.models import AdsterraSnapshot

log = logging.getLogger(__name__)

BASE_URL = "https://api3.adsterratools.com/publisher"


class AdsterraClient:
    def __init__(self, api_key: str | None = None,
                 tenant: str | None = None) -> None:
        # v0.12.109 — per-tenant key lookup for multi-publisher
        # support. ADSTERRA_API_KEY_<TENANT_UPPER> wins over the
        # shared ADSTERRA_API_KEY fallback. Lets chef attach multiple
        # Adsterra accounts and route campaigns to different ones.
        if api_key:
            self.api_key = api_key
        elif tenant:
            key = (f"ADSTERRA_API_KEY_"
                    f"{tenant.strip().upper().replace('-', '_')}")
            self.api_key = (os.environ.get(key)
                             or os.environ.get("ADSTERRA_API_KEY")
                             or "")
        else:
            self.api_key = os.environ.get("ADSTERRA_API_KEY") or ""
        self.tenant = tenant
        self._c = httpx.Client(
            base_url=BASE_URL,
            headers={"X-API-Key": self.api_key} if self.api_key else {},
            timeout=20.0,
        )

    def available(self) -> bool:
        return bool(self.api_key)

    def domains(self) -> list[dict[str, Any]]:
        try:
            r = self._c.get("/domains.json")
            r.raise_for_status()
            return r.json().get("items", [])
        except Exception as e:
            log.warning("adsterra domains fetch failed: %r", e)
            return []

    def stats(self, *, start: dt.date, end: dt.date,
               group_by: tuple[str, ...] = ("date", "placement", "country"),
               ) -> list[dict[str, Any]]:
        try:
            params: list[tuple[str, str]] = [
                ("start_date", start.isoformat()),
                ("finish_date", end.isoformat()),
            ]
            for g in group_by:
                params.append(("group_by[]", g))
            r = self._c.get("/stats.json", params=params)
            r.raise_for_status()
            items = r.json().get("items", [])
            # v0.12.57: record success so Dashboard can show
            # "last sync 3m ago ✓" and alert chef on silent outages.
            sync_status.mark_ok(len(items))
            return items
        except Exception as e:
            log.warning("adsterra stats fetch failed: %r", e)
            sync_status.mark_fail(repr(e))
            return []

    def today_snapshots(self) -> list[AdsterraSnapshot]:
        today = dt.date.today()
        rows = self.stats(start=today, end=today)
        now = dt.datetime.now(dt.timezone.utc)
        out: list[AdsterraSnapshot] = []
        for row in rows:
            imps = int(row.get("impression") or row.get("impressions") or 0)
            clicks = int(row.get("clicks") or 0)
            revenue = float(row.get("revenue") or 0.0)
            cpm = (revenue / imps * 1000.0) if imps else 0.0
            cpc = (revenue / clicks) if clicks else 0.0
            ctr = (clicks / imps) if imps else 0.0
            ivt_imps = int(row.get("ivt_impression") or 0)
            out.append(AdsterraSnapshot(
                captured_at=now,
                placement_id=str(row.get("placement") or row.get("placement_id") or ""),
                country=row.get("country"),
                impressions=imps, clicks=clicks,
                cpm=round(cpm, 3), cpc=round(cpc, 4),
                ctr=round(ctr, 4), revenue=round(revenue, 4),
                ivt_flagged=ivt_imps > max(1, imps * 0.10),
                raw=row,
            ))
        return out

    def close(self) -> None:
        self._c.close()


class _SyncStatus:
    """Tracks the health of the Adsterra API sync so the Dashboard can
    show 'last sync X min ago ✓' or 'FAILED Y min ago' and chef can
    tell if revenue data is stale vs truly zero.

    v0.12.57 — module-level singleton, thread-safe via lock.
    """
    def __init__(self) -> None:
        import threading
        self._lock = threading.Lock()
        self.last_ok_at: dt.datetime | None = None
        self.last_ok_items: int = 0
        self.last_fail_at: dt.datetime | None = None
        self.last_fail_reason: str = ""
        self.consecutive_fails: int = 0

    def mark_ok(self, items: int) -> None:
        with self._lock:
            self.last_ok_at = dt.datetime.now(dt.timezone.utc)
            self.last_ok_items = items
            self.consecutive_fails = 0

    def mark_fail(self, reason: str) -> None:
        with self._lock:
            self.last_fail_at = dt.datetime.now(dt.timezone.utc)
            self.last_fail_reason = reason[:200]
            self.consecutive_fails += 1

    def snapshot(self) -> dict:
        with self._lock:
            now = dt.datetime.now(dt.timezone.utc)
            ok_age_s = None
            if self.last_ok_at:
                ok_age_s = int((now - self.last_ok_at).total_seconds())
            fail_age_s = None
            if self.last_fail_at:
                fail_age_s = int((now - self.last_fail_at).total_seconds())
            healthy = (
                self.last_ok_at is not None
                and self.consecutive_fails == 0
            )
            return {
                "healthy": healthy,
                "last_ok_at":        self.last_ok_at.isoformat() if self.last_ok_at else None,
                "last_ok_age_s":     ok_age_s,
                "last_ok_items":     self.last_ok_items,
                "last_fail_at":      self.last_fail_at.isoformat() if self.last_fail_at else None,
                "last_fail_age_s":   fail_age_s,
                "last_fail_reason":  self.last_fail_reason or None,
                "consecutive_fails": self.consecutive_fails,
            }


sync_status = _SyncStatus()
