from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


# v0.12.110 — bounds and enums for postback hardening.
_ALLOWED_STATUSES = frozenset({"approved", "pending", "rejected"})
_MAX_PAYOUT_PER_HIT_USD = 50.0  # defensive cap; Adsterra CPA rarely > $5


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
        # v0.12.110 — sanity bounds. A spoofed/corrupt postback with
        # payout=99999999 would otherwise inflate guard's CPM reading
        # and amplify traffic right before a ban.
        if payout < 0:
            payout = 0.0
        if payout > _MAX_PAYOUT_PER_HIT_USD:
            payout = _MAX_PAYOUT_PER_HIT_USD
        # v0.12.110 — status enum validation. Any non-enum value is
        # coerced to "pending" (safe default: not counted as revenue).
        status_raw = (qs.get("status") or "approved").lower().strip()
        status = status_raw if status_raw in _ALLOWED_STATUSES else "pending"
        return cls(
            campaign_id=campaign_id,
            click_id=qs.get("click_id") or qs.get("subid") or qs.get("aff_sub"),
            payout_usd=payout,
            status=status,
            offer_id=qs.get("offer_id") or qs.get("offer"),
            geo=(qs.get("country") or qs.get("geo") or "").upper() or None,
            received_at=datetime.now(timezone.utc),
            raw=dict(qs),
        )
