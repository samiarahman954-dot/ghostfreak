"""Cron job targets.

These are the actual `async def` callables the CronRunner fires. Each
is small, logs its own start/end, catches its own errors so the runner's
catch is only a last resort."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


async def job_housekeep() -> None:
    """Promote nursery → active (once profiles are >= 7 days old) and
    retire exhausted active profiles."""
    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.profiles.vault import ProfileVault
        with db_session() as s:
            v = ProfileVault(s)
            promoted = v.promote_graduates()
            retired = v.retire_exhausted()
        log.info("cron.housekeep: promoted=%d retired=%d",
                 promoted, retired)
    except Exception as e:
        log.exception("cron.housekeep failed: %r", e)


async def job_guard_sweep() -> None:
    """Pull latest Adsterra metrics and update per-campaign throttle /
    pause state. No-op if no API key configured."""
    try:
        import os
        if not os.environ.get("ADSTERRA_API_KEY"):
            log.debug("cron.guard_sweep: ADSTERRA_API_KEY unset, skipping")
            return
        # The guard's real API is a class with sweep(session, campaign_ids).
        # Pass every known campaign so the sweep covers the whole set.
        from ghosttraffic.metrics.guard import MetricsGuard
        from ghosttraffic.campaigns.store import CampaignStore
        from ghosttraffic.db.session import db_session
        cids = [c.id for c in CampaignStore().list()]
        if not cids:
            log.debug("cron.guard_sweep: no campaigns registered")
            return
        with db_session() as session:
            results = await MetricsGuard().sweep(session, cids)
        log.info("cron.guard_sweep: evaluated %d campaigns",
                 len(results))
    except Exception as e:
        log.exception("cron.guard_sweep failed: %r", e)


async def job_db_backup() -> None:
    """Copy the SQLite DB to a timestamped file under GT_HOME/backups/
    and prune older copies beyond retention. No-op on non-sqlite."""
    try:
        from ghosttraffic.db.backup import make_backup
        p = make_backup()
        if p:
            log.info("cron.db_backup: wrote %s", p.name)
    except Exception as e:
        log.exception("cron.db_backup failed: %r", e)


async def job_age_nursery() -> None:
    """Walk every nursery profile older than 24h and seed a synthetic
    browsing history so when they graduate to active, their first session
    cookies/localStorage look lived-in rather than fresh-boot."""
    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import Profile
        from ghosttraffic.profiles.aging import seed_if_needed
        seeded = 0
        with db_session() as s:
            # Hasattr check keeps this safe on older schemas where
            # `seed_history` column may not yet exist.
            if not hasattr(Profile, "seed_history"):
                log.debug("cron.age_nursery: seed_history column not in "
                          "schema; skipping (older DB)")
                return
            for p in s.query(Profile).filter(
                    Profile.state == "nursery").limit(500):
                if seed_if_needed(p):
                    seeded += 1
            s.commit()
        log.info("cron.age_nursery: seeded %d profiles", seeded)
    except Exception as e:
        log.exception("cron.age_nursery failed: %r", e)


async def job_profile_restock() -> None:
    """Keep the active+nursery pool at GT_PROFILE_POOL_TARGET by
    generating new profiles when retirement shrinks the pool. Opt-out
    with GT_PROFILE_AUTO_RESTOCK=0 for anyone who prefers manual
    control. Runs every 6h by default."""
    import os
    if os.environ.get("GT_PROFILE_AUTO_RESTOCK", "1") not in {"1", "true",
                                                                "yes"}:
        log.debug("cron.restock: disabled by env, skipping")
        return

    try:
        target = int(os.environ.get("GT_PROFILE_POOL_TARGET", "1000"))
    except ValueError:
        target = 1000
    if target <= 0:
        return

    # Cap how many we create per run so one restock call never blocks
    # the loop for minutes on a very depleted pool.
    try:
        batch_cap = int(os.environ.get("GT_PROFILE_RESTOCK_BATCH", "200"))
    except ValueError:
        batch_cap = 200
    batch_cap = max(1, min(batch_cap, 1000))

    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import Profile
        from ghosttraffic.profiles.generator import ProfileGenerator
        from ghosttraffic.profiles.vault import ProfileVault
        with db_session() as s:
            live = s.query(Profile).filter(
                Profile.state.in_(["active", "nursery"])).count()
            deficit = target - live
            if deficit <= 0:
                log.debug("cron.restock: pool at %d (target %d), nothing "
                          "to do", live, target)
                return
            to_make = min(deficit, batch_cap)
            gen = ProfileGenerator()
            blueprints = gen.generate_many(to_make)
            created_ids = ProfileVault(s).bulk_create(blueprints)
            s.commit()
            made = len(created_ids)
        log.info("cron.restock: pool=%d/%d deficit=%d, created=%d",
                 live, target, deficit, made)
    except Exception as e:
        log.exception("cron.restock failed: %r", e)


async def job_weekly_report() -> None:
    """Build a weekly summary (sessions, impressions, revenue, errors)
    and send it through any configured alert sink (Telegram/Slack/webhook).
    Silent no-op if no sink is configured."""
    import os
    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import ProfileSession
        from datetime import datetime, timedelta
        cutoff = datetime.utcnow() - timedelta(days=7)
        with db_session() as s:
            # Column is `started_at` (session start time), not `created_at`.
            rows = s.query(ProfileSession).filter(
                ProfileSession.started_at >= cutoff).all()
            sessions = len(rows)
            ok = sum(1 for r in rows if r.outcome == "success")
            fail = sessions - ok
            impr = sum(getattr(r, "impressions", 0) or 0 for r in rows)
            clicks = sum(getattr(r, "smartlink_clicks", 0) or 0 for r in rows)
        text = (
            f"GhostTraffic weekly report\n"
            f"  Sessions: {sessions}  (ok: {ok}  fail: {fail})\n"
            f"  Impressions: {impr}\n"
            f"  Smartlink clicks: {clicks}\n"
            f"  Success rate: {(ok/sessions*100):.1f}%"
            if sessions else "No sessions recorded in the last 7 days."
        )
        # Reuse the alerts module's sink router — falls back to log if no
        # sink is configured, which is harmless.
        try:
            from ghosttraffic.obs.alerts import alert_sink
            await alert_sink.emit("weekly_report", "ghosttraffic",
                                   text, force=True)
        except Exception as e:
            log.info("weekly report (sink error, logging only): %s\n%s",
                     e, text)
    except Exception as e:
        log.exception("cron.weekly_report failed: %r", e)
