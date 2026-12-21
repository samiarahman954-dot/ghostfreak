from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.campaigns.store import CampaignStore
from ghosttraffic.db.models import (
    AlertLog,
    CampaignState,
    MetricSnapshot,
    Profile,
    ProfileSession,
)
from ghosttraffic.db.session import db_session
from ghosttraffic.metrics.guard import MetricsGuard
from ghosttraffic.obs.logs import log_bus
from ghosttraffic.profiles.generator import ProfileGenerator
from ghosttraffic.profiles.vault import ProfileVault
from ghosttraffic.proxies.circuit import breaker
from ghosttraffic.scheduler.planner import commit_plan
from ghosttraffic.scheduler.queue import JobQueue
from ghosttraffic.security.auth import require_token


# Dev convenience: when $GT_DISABLE_AUTH is set, auth is bypassed. For
# production it stays enforced on every mutating endpoint.
def _deps() -> list:
    if os.environ.get("GT_DISABLE_AUTH"):
        return []
    return [Depends(require_token)]


router = APIRouter(dependencies=_deps())

_pool_task: asyncio.Task | None = None


@router.get("/health")
def health() -> dict:
    return {"ok": True, "version": "0.10.5"}


class ProfileGenRequest(BaseModel):
    count: int = 100


@router.post("/profiles/generate")
def profiles_generate(req: ProfileGenRequest) -> dict:
    gen = ProfileGenerator()
    bps = gen.generate_many(req.count)
    with db_session() as s:
        ids = ProfileVault(s).bulk_create(bps)
    return {"created": len(ids)}


@router.get("/profiles")
def profiles_list(limit: int = 50) -> dict:
    with db_session() as s:
        rows = s.execute(
            select(Profile).order_by(Profile.created_at.desc()).limit(limit)
        ).scalars().all()
        counts = ProfileVault(s).count_by_state()
        payload = [{
            "id": str(p.id), "label": p.label, "state": p.state.value,
            "device": p.device_type.value, "browser": p.browser.value,
            "os": f"{p.os_family.value} {p.os_version}",
            "country": p.geo_country, "city": p.geo_city,
            "sessions": p.session_count, "health": round(p.health_score, 2),
        } for p in rows]
    return {"items": payload, "counts": counts}


@router.post("/profiles/housekeep")
def profiles_housekeep() -> dict:
    with db_session() as s:
        v = ProfileVault(s)
        promoted = v.promote_graduates()
        retired = v.retire_exhausted()
    return {"promoted": promoted, "retired": retired}


class CampaignIn(BaseModel):
    id: str
    name: str
    target_url: str
    target_urls_extra: list[str] = []
    smartlink_selector: str | None = None
    smartlink_url: str | None = None
    target_keywords: list[str] = []
    target_dwell_seconds_min: int = 90
    target_dwell_seconds_max: int = 300
    smartlink_click_probability: float = 0.60
    geo_allowlist: list[str] = ["US", "GB", "CA", "AU", "DE"]
    device_allowlist: list[str] = ["mobile", "desktop"]
    adsterra_placement_ids: list[str] = []
    daily_session_cap: int | None = None
    daily_revenue_cap: float | None = None
    daily_impression_cap: int | None = None
    cooldown_fail_threshold: int = 10
    cooldown_minutes: int = 30
    funnel_steps: list[dict] = []
    view_only_mode: bool = False
    tab_switch_probability: float = 0.15
    revisit_schedule_days: list[int] = []
    referrer_chain_depth: int = 0


@router.post("/campaigns")
def campaign_create(c: CampaignIn) -> dict:
    host = urlparse(c.target_url).hostname or ""
    camp = Campaign(**c.model_dump(), target_hostname=host)
    CampaignStore().save(camp)
    return {"ok": True, "id": c.id}


@router.get("/campaigns")
def campaigns_list() -> dict:
    return {"items": [c.model_dump() for c in CampaignStore().list()]}


@router.delete("/campaigns/{cid}")
def campaign_delete(cid: str) -> dict:
    return {"deleted": CampaignStore().delete(cid)}


class PlanDayRequest(BaseModel):
    campaign_id: str
    sessions: int = 200


@router.post("/scheduler/plan-day")
def scheduler_plan_day(req: PlanDayRequest) -> dict:
    camp = CampaignStore().load(req.campaign_id)
    if not camp:
        raise HTTPException(404, "campaign not found")
    try:
        n = commit_plan(camp, target_sessions=req.sessions)
    except Exception as e:
        # Convert any planner / queue error into a clean 422 so the UI toast
        # shows a readable reason instead of "500 Internal Server Error".
        import logging
        logging.getLogger(__name__).exception("plan_day failed for %s", req.campaign_id)
        raise HTTPException(422, f"plan_day failed: {type(e).__name__}: {e}")
    return {"enqueued": n}


@router.post("/scheduler/start")
async def scheduler_start(concurrency: int = 3, headless: bool = True) -> dict:
    global _pool_task
    if _pool_task and not _pool_task.done():
        return {"status": "already_running"}
    from ghosttraffic.scheduler.pool import WorkerPool
    pool = WorkerPool(concurrency=concurrency, headless=headless)
    _pool_task = asyncio.create_task(pool.run())
    return {"status": "started", "concurrency": concurrency}


@router.post("/scheduler/stop")
async def scheduler_stop() -> dict:
    global _pool_task
    if not _pool_task:
        return {"status": "not_running"}
    _pool_task.cancel()
    try:
        await _pool_task
    except (asyncio.CancelledError, Exception):
        pass
    _pool_task = None
    return {"status": "stopped"}


@router.get("/scheduler/status")
def scheduler_status() -> dict:
    return {
        "running": bool(_pool_task and not _pool_task.done()),
        "queue": JobQueue().stats(),
    }


@router.get("/stats/today")
def stats_today() -> dict:
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    with db_session() as s:
        totals = s.execute(
            select(
                func.coalesce(func.sum(ProfileSession.impressions), 0),
                func.coalesce(func.sum(ProfileSession.smartlink_clicks), 0),
                func.count(ProfileSession.id),
            ).where(ProfileSession.started_at >= cutoff)
        ).one()
        rev = s.execute(
            select(func.coalesce(func.sum(MetricSnapshot.revenue), 0))
            .where(MetricSnapshot.captured_at >= cutoff)
        ).scalar_one()
    return {
        "impressions": int(totals[0]),
        "smartlink_clicks": int(totals[1]),
        "sessions": int(totals[2]),
        "revenue_estimate": round(float(rev), 4),
    }


@router.get("/stats/cohorts")
def stats_cohorts() -> dict:
    """Session outcomes grouped by (entry_method, country, chronotype)."""
    with db_session() as s:
        rows = s.execute(
            select(
                ProfileSession.entry_method, Profile.geo_country,
                Profile.chronotype,
                func.count(ProfileSession.id).label("n"),
                func.sum(ProfileSession.impressions).label("imps"),
                func.sum(ProfileSession.smartlink_clicks).label("clicks"),
            ).join(Profile, Profile.id == ProfileSession.profile_id)
             .group_by(ProfileSession.entry_method, Profile.geo_country,
                       Profile.chronotype)
        ).all()
    out = []
    for r in rows:
        n = int(r.n or 0)
        imps = int(r.imps or 0)
        clicks = int(r.clicks or 0)
        out.append({
            "entry": r.entry_method, "country": r.geo_country,
            "chronotype": r.chronotype, "sessions": n,
            "impressions": imps, "smartlink_clicks": clicks,
            "ctr": round(clicks / imps, 4) if imps else 0.0,
        })
    return {"items": out}


@router.get("/traces")
def traces_list(limit: int = 50, campaign_id: str | None = None) -> dict:
    with db_session() as s:
        q = select(ProfileSession).order_by(ProfileSession.started_at.desc())
        if campaign_id:
            q = q.where(ProfileSession.campaign_id == campaign_id)
        rows = s.execute(q.limit(limit)).scalars().all()
        out = [{
            "id": str(r.id),
            "campaign": r.campaign_id,
            "profile": str(r.profile_id),
            "outcome": r.outcome,
            "entry": r.entry_method,
            "keyword": r.keyword_used,
            "impressions": r.impressions,
            "smartlink_clicks": r.smartlink_clicks,
            "dwell": round(r.dwell_seconds, 2),
            "error": r.error_reason,
            "started": r.started_at.isoformat() if r.started_at else None,
            "trace_dir": r.trace_dir,
            "steps": r.journey_steps or [],
        } for r in rows]
    return {"items": out}


@router.get("/traces/{session_id}/artifacts")
def trace_artifacts(session_id: str) -> dict:
    from ghosttraffic.obs.traces import trace_root
    root = trace_root() / session_id
    if not root.exists():
        raise HTTPException(404, "no such trace dir")
    files = sorted(root.iterdir())
    return {"files": [f.name for f in files]}


@router.post("/guard/sweep")
async def guard_sweep() -> dict:
    camps = [c.id for c in CampaignStore().list()]
    with db_session() as s:
        decisions = await MetricsGuard().sweep(s, camps)
    return {
        cid: {"paused": d.paused, "throttle": d.throttle, "reasons": d.reasons}
        for cid, d in decisions.items()
    }


@router.get("/guard/status")
def guard_status() -> dict:
    with db_session() as s:
        rows = s.execute(select(CampaignState)).scalars().all()
    return {
        "items": [{
            "campaign_id": r.campaign_id,
            "paused": r.paused,
            "throttle": r.throttle_factor,
            "last_alert": r.last_alert,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            "today_sessions": r.today_sessions,
            "today_revenue": r.today_revenue,
            "cooldown_until": r.cooldown_until.isoformat()
                              if r.cooldown_until else None,
        } for r in rows]
    }


@router.post("/guard/resume/{cid}")
def guard_resume(cid: str) -> dict:
    """Manual un-pause / clear cooldown."""
    from ghosttraffic.metrics.store import MetricsStore
    with db_session() as s:
        store = MetricsStore(s)
        st = store.get_state(cid)
        st.paused = False
        st.cooldown_until = None
        st.throttle_factor = 1.0
        st.last_alert = "manual_resume"
        st.consecutive_failures = 0
    return {"ok": True, "campaign": cid}


@router.get("/proxy/circuits")
def proxy_circuits() -> dict:
    return breaker.status()


@router.get("/alerts")
def alerts_list(limit: int = 50) -> dict:
    with db_session() as s:
        rows = s.execute(
            select(AlertLog).order_by(AlertLog.created_at.desc()).limit(limit)
        ).scalars().all()
        return {"items": [{
            "id": str(r.id), "kind": r.kind, "scope": r.scope,
            "message": r.message, "delivered": r.delivered,
            "created_at": r.created_at.isoformat(),
            "error": r.delivery_error,
        } for r in rows]}


@router.get("/logs")
def logs_snapshot(limit: int = 500) -> dict:
    return {"items": log_bus.snapshot(limit=limit)}
