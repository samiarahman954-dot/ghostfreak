from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ghosttraffic.db.models import CampaignState, MetricSnapshot
from ghosttraffic.metrics.models import AdsterraSnapshot


class MetricsStore:
    def __init__(self, session: Session) -> None:
        self.s = session

    def persist(self, campaign_id: str, snaps: list[AdsterraSnapshot]) -> int:
        for sn in snaps:
            self.s.add(MetricSnapshot(
                id=uuid.uuid4(),
                captured_at=sn.captured_at,
                source="adsterra",
                campaign_id=campaign_id,
                placement_id=sn.placement_id,
                country=sn.country,
                impressions=sn.impressions,
                clicks=sn.clicks,
                cpm=sn.cpm, cpc=sn.cpc, ctr=sn.ctr,
                revenue=sn.revenue,
                ivt_flagged=sn.ivt_flagged,
                raw=sn.raw,
            ))
        return len(snaps)

    def rolling_window(self, campaign_id: str, hours: int) -> list[MetricSnapshot]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        return list(self.s.execute(
            select(MetricSnapshot).where(
                and_(MetricSnapshot.campaign_id == campaign_id,
                     MetricSnapshot.captured_at >= cutoff)
            ).order_by(MetricSnapshot.captured_at.asc())
        ).scalars().all())

    def get_state(self, campaign_id: str) -> CampaignState:
        st = self.s.get(CampaignState, campaign_id)
        if not st:
            st = CampaignState(campaign_id=campaign_id)
            self.s.add(st)
            self.s.flush()
        return st

    def set_state(self, campaign_id: str, *,
                   paused: bool | None = None,
                   throttle: float | None = None,
                   alert: str | None = None) -> CampaignState:
        st = self.get_state(campaign_id)
        if paused is not None:
            st.paused = paused
        if throttle is not None:
            st.throttle_factor = throttle
        if alert is not None:
            st.last_alert = alert
        self.s.flush()
        return st
