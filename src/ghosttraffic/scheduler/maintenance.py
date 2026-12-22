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
        from ghosttraffic.metrics.adsterra import AdsterraClient
        from ghosttraffic.metrics.guard import sweep_all
        client = AdsterraClient()
        results = await sweep_all(client)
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
        from ghosttraffic.profiles.aging import seed_if_needed
        from ghosttraffic.profiles.models import Profile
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
