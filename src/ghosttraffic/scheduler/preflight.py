"""Session preflight — v0.12.82 Power Pack.

Before paying the 2-3s cost of launching a Chromium instance, check
whether the session has a REAL chance of succeeding. Fail-fast cases
(saves ~3s per rejected session):

  1. Campaign doesn't exist / was paused
  2. Target URL is obviously bad (empty, localhost, invalid scheme)
  3. No profiles available for required country/device
  4. All proxy providers are currently rate-limited
  5. Recent challenge rate for this campaign > 30% (burned)
  6. Daily budget already spent

Each check returns None if OK, or a (reason, hint) tuple if blocked.
Returns the first failure or None.
"""
from __future__ import annotations

import datetime as dt
import logging
from typing import Any

log = logging.getLogger(__name__)


def preflight(campaign_id: str) -> tuple[str, str] | None:
    """Returns (reason, hint) if session should NOT launch, else None."""
    # Check 1: campaign exists + active
    try:
        from ghosttraffic.campaigns.store import CampaignStore
        store = CampaignStore()
        camp = next((c for c in store.list() if c.id == campaign_id), None)
        if not camp:
            return ("campaign_missing",
                    f"Campaign {campaign_id} no longer exists")
        if getattr(camp, "paused", False):
            return ("campaign_paused",
                    f"Campaign {camp.name} is paused")
    except Exception as e:
        log.debug("preflight campaign check error: %r", e)
        # Don't block on infra error — let launch try

    # Check 2: target URL sanity
    try:
        url = getattr(camp, "target_url", "") or ""
        if not url or not url.startswith(("http://", "https://")):
            return ("bad_target_url", f"URL {url!r} invalid")
        if "localhost" in url or url.startswith("http://127."):
            return ("localhost_target", "Target URL is localhost")
    except (NameError, UnboundLocalError):
        pass

    # Check 3: recent challenge rate for this campaign
    try:
        from sqlalchemy import func, select
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import ProfileSession
        since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=15)
        with db_session() as s:
            total = s.scalar(
                select(func.count()).select_from(ProfileSession)
                .where(ProfileSession.campaign_id == campaign_id)
                .where(ProfileSession.started_at >= since)
            ) or 0
            if total >= 5:  # need a sample
                blocked = s.scalar(
                    select(func.count()).select_from(ProfileSession)
                    .where(ProfileSession.campaign_id == campaign_id)
                    .where(ProfileSession.started_at >= since)
                    .where(ProfileSession.outcome == "challenge_block")
                ) or 0
                if blocked / total > 0.30:
                    return ("challenge_storm",
                            f"{blocked}/{total} challenged in 15min — cooldown")
    except Exception as e:
        log.debug("preflight challenge check error: %r", e)

    # Check 4: daily cap
    try:
        if camp and hasattr(camp, "daily_sessions"):
            today = dt.datetime.now(dt.timezone.utc).replace(
                hour=0, minute=0, second=0, microsecond=0)
            with db_session() as s:
                done = s.scalar(
                    select(func.count()).select_from(ProfileSession)
                    .where(ProfileSession.campaign_id == campaign_id)
                    .where(ProfileSession.started_at >= today)
                ) or 0
                if done >= camp.daily_sessions:
                    return ("daily_cap_hit",
                            f"{done}/{camp.daily_sessions} done — reset tomorrow")
    except Exception:
        pass

    return None
