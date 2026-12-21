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
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.environ.get("ADSTERRA_API_KEY") or ""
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
            return r.json().get("items", [])
        except Exception as e:
            log.warning("adsterra stats fetch failed: %r", e)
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
