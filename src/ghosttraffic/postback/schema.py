from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass
class PostbackEvent:
    """One Adsterra S2S postback hit, normalized across their macros."""
    campaign_id: str
    click_id: str | None
    payout_usd: float
    status: str           # "approved" | "pending" | "rejected"
    offer_id: str | None
    geo: str | None
    received_at: datetime
    raw: dict[str, Any]

    @classmethod
    def from_query(cls, campaign_id: str, qs: dict[str, Any]) -> "PostbackEvent":
        payout_raw = qs.get("payout") or qs.get("sum") or qs.get("revenue") or 0
        try:
            payout = float(payout_raw)
        except (TypeError, ValueError):
            payout = 0.0
        return cls(
            campaign_id=campaign_id,
            click_id=qs.get("click_id") or qs.get("subid") or qs.get("aff_sub"),
            payout_usd=payout,
            status=(qs.get("status") or "approved").lower(),
            offer_id=qs.get("offer_id") or qs.get("offer"),
            geo=(qs.get("country") or qs.get("geo") or "").upper() or None,
            received_at=datetime.now(timezone.utc),
            raw=dict(qs),
        )
