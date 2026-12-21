from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class AdsterraSnapshot:
    captured_at: datetime
    placement_id: str | None
    country: str | None
    impressions: int
    clicks: int
    cpm: float
    cpc: float
    ctr: float
    revenue: float
    ivt_flagged: bool
    raw: dict = field(default_factory=dict)
