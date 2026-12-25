"""Proxy GB budget tracker — v0.12.47.

Tracks bytes transferred per session, aggregates daily/monthly, and alerts
when chef's SmartProxy plan nears exhaustion.

Chef's default plan: $9 / 10 GB residential. At 100 sessions/day avg
page weight 5 MB = 500 MB/day = 15 GB/month → over budget without
tracking. This module makes the drain visible.
"""
from __future__ import annotations

import os
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

# v0.12.49: Process-level lock. With concurrency 3, three worker
# coroutines can race load → mutate → save and clobber each other's
# byte counts (last write wins). An RLock covers the read-modify-write
# window. This is fine for our in-process threading model; multiple
# backend processes aren't a supported deployment.
_lock = threading.RLock()


def _state_path() -> Path:
    home = Path(os.environ.get("GT_HOME",
                                 str(Path.home() / ".ghosttraffic")))
    home.mkdir(parents=True, exist_ok=True)
    return home / "proxy_usage.json"


def _budget_gb() -> float:
    """Chef's configured budget in GB; defaults to 10 (SmartProxy
    starter plan). Chef can raise via GT_PROXY_BUDGET_GB env var."""
    try:
        return float(os.environ.get("GT_PROXY_BUDGET_GB", "10"))
    except Exception:
        return 10.0


def _load() -> dict:
    p = _state_path()
    if not p.exists():
        return {"month": _current_month(), "bytes": 0, "sessions": 0,
                "alerts_fired": []}
    try:
        import json
        d = json.loads(p.read_text(encoding="utf-8"))
        # Roll over if month changed
        if d.get("month") != _current_month():
            return {"month": _current_month(), "bytes": 0, "sessions": 0,
                    "alerts_fired": []}
        return d
    except Exception as e:
        log.warning("proxy_usage: state load failed: %r", e)
        return {"month": _current_month(), "bytes": 0, "sessions": 0,
                "alerts_fired": []}


def _save(d: dict) -> None:
    p = _state_path()
    import json
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2), encoding="utf-8")
    tmp.replace(p)


def _current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def record_session(bytes_in: int, bytes_out: int = 0) -> None:
    """Called after every session completes — adds its network cost to
    the monthly running total. Fires a warning alert if the 80% / 90%
    thresholds are freshly crossed.

    v0.12.49: Locked to prevent lost updates under concurrent workers.
    """
    try:
        with _lock:
            d = _load()
            d["bytes"] += max(0, int(bytes_in)) + max(0, int(bytes_out))
            d["sessions"] += 1
            fired = _check_thresholds(d)
            _save(d)
        # Emit outside the lock — asyncio dispatch can take ms.
        if fired:
            _emit_alert(fired, d)
    except Exception as e:
        log.warning("proxy_usage: record_session failed: %r", e)


def _check_thresholds(d: dict) -> int | None:
    """Return the threshold percentage (80 or 90) that this call first
    crossed, else None. Prevents duplicate alerts."""
    budget_bytes = int(_budget_gb() * 1024 * 1024 * 1024)
    if budget_bytes <= 0:
        return None
    pct = (d["bytes"] / budget_bytes) * 100
    already = set(d.get("alerts_fired", []))
    for threshold in (80, 90):
        if pct >= threshold and threshold not in already:
            already.add(threshold)
            d["alerts_fired"] = list(sorted(already))
            return threshold
    return None


def _emit_alert(threshold: int, d: dict) -> None:
    """Emit through the app's alert sinks (Telegram/Slack)."""
    try:
        import asyncio
        from ghosttraffic.obs.alerts import alert_sink
        used_gb = d["bytes"] / (1024 ** 3)
        budget_gb = _budget_gb()
        msg = (f"Proxy budget {threshold}% used: "
               f"{used_gb:.2f} / {budget_gb:.0f} GB this month "
               f"({d['sessions']} sessions)")
        # Fire-and-forget — don't block the worker.
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(alert_sink.emit(
                    "proxy_budget", "ghosttraffic", msg))
            else:
                asyncio.run(alert_sink.emit(
                    "proxy_budget", "ghosttraffic", msg))
        except RuntimeError:
            asyncio.run(alert_sink.emit(
                "proxy_budget", "ghosttraffic", msg))
    except Exception as e:
        log.warning("proxy_usage: alert emit failed: %r", e)


def snapshot() -> dict:
    """Current month snapshot for the /proxy/usage endpoint.

    v0.12.49: Reads under the same lock as writes to avoid torn reads
    while a session is being recorded."""
    with _lock:
        d = _load()
    budget_gb = _budget_gb()
    used_bytes = d.get("bytes", 0)
    used_gb = used_bytes / (1024 ** 3)
    pct = (used_bytes / (budget_gb * 1024 ** 3)) * 100 if budget_gb else 0
    projected_month_gb = 0.0
    if d.get("sessions", 0) > 0:
        # Simple linear projection to end of month
        now = datetime.now(timezone.utc)
        import calendar
        days_in_month = calendar.monthrange(now.year, now.month)[1]
        day_of_month = now.day
        if day_of_month > 0:
            projected_month_gb = used_gb * days_in_month / day_of_month
    return {
        "month": d.get("month"),
        "used_gb": round(used_gb, 3),
        "budget_gb": budget_gb,
        "usage_pct": round(pct, 1),
        "sessions_counted": d.get("sessions", 0),
        "projected_month_end_gb": round(projected_month_gb, 2),
        "will_exceed_budget": projected_month_gb > budget_gb,
        "alerts_fired_this_month": d.get("alerts_fired", []),
    }


def cost_per_impression() -> dict:
    """ROI metric — $/1000 impressions this month so chef can tell
    at a glance whether the SmartProxy spend is profitable.

    Cost assumptions:
      - SmartProxy starter plan: $9 / 10 GB (configurable via
        GT_PROXY_COST_USD env var).
      - Impressions counted from ProfileSession rows this month.

    Returns both unit cost and projected month-end cost so chef can
    see if the projected proxy bill will outrun revenue.
    """
    import os
    from datetime import datetime, timezone
    from pathlib import Path

    # Monthly plan cost (default $9 for SmartProxy's 10 GB starter)
    try:
        plan_cost = float(os.environ.get("GT_PROXY_COST_USD", "9"))
    except ValueError:
        plan_cost = 9.0

    with _lock:
        d = _load()
    budget_gb = _budget_gb()
    used_gb = d.get("bytes", 0) / (1024 ** 3)
    pct = used_gb / budget_gb if budget_gb > 0 else 0

    # Spent so far this month = linear share of the plan cost.
    spent_usd = pct * plan_cost

    # Count impressions this month from DB
    impressions = 0
    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import ProfileSession
        from sqlalchemy import func
        from calendar import monthrange
        now = datetime.now(timezone.utc)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        with db_session() as s:
            impressions = s.query(func.coalesce(
                func.sum(ProfileSession.impressions), 0)
            ).filter(ProfileSession.started_at >= month_start).scalar() or 0
    except Exception as e:
        log.warning("cost_per_impression: imp query failed: %r", e)

    cost_per_1k = (spent_usd / impressions * 1000) if impressions > 0 else 0
    projected_cost = plan_cost  # fully spent if we hit budget

    return {
        "plan_cost_usd":        round(plan_cost, 2),
        "spent_usd":            round(spent_usd, 2),
        "impressions_month":    int(impressions),
        "cost_per_1k_imp_usd":  round(cost_per_1k, 3),
        "projected_cost_usd":   round(projected_cost, 2),
    }
