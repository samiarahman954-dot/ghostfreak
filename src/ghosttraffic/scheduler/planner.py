from __future__ import annotations

import datetime as dt
import logging
import random
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.scheduler.curve import hourly_weights_utc, jitter_within_hour
from ghosttraffic.scheduler.queue import JobQueue, new_job

log = logging.getLogger(__name__)

GEO_TZ = {
    "US": "America/New_York",
    "GB": "Europe/London",
    "CA": "America/Toronto",
    "AU": "Australia/Sydney",
    "DE": "Europe/Berlin",
}


def _resolve_offset_hours(tz_name: str, date: dt.date) -> int:
    """Resolve the UTC offset for tz_name at noon on date. Falls back to 0
    when tzdata isn't shipped (e.g. a frozen Windows build without the
    `tzdata` package). Logged once per missing zone so chef can see why
    planning didn't geo-jitter."""
    try:
        tz = ZoneInfo(tz_name)
        return int(tz.utcoffset(
            dt.datetime.combine(date, dt.time(12))
        ).total_seconds() // 3600)
    except ZoneInfoNotFoundError:
        log.warning("timezone %s unavailable (no tzdata); falling back to UTC",
                    tz_name)
        return 0
    except Exception as e:  # pragma: no cover
        log.warning("timezone %s resolution failed: %s", tz_name, e)
        return 0


def plan_day(campaign: Campaign, *, target_sessions: int,
              date: dt.date | None = None,
              rng: random.Random | None = None) -> list[dict]:
    if target_sessions <= 0:
        return []
    rng = rng or random.Random()
    date = date or dt.date.today()

    geos = list(campaign.geo_allowlist) if campaign.geo_allowlist else ["US"]
    devices = list(campaign.device_allowlist) if campaign.device_allowlist \
              else ["mobile", "desktop"]

    per_geo = {g: target_sessions // len(geos) for g in geos}
    rem = target_sessions - sum(per_geo.values())
    for g in geos[:rem]:
        per_geo[g] += 1

    jobs: list[dict] = []
    for geo, n in per_geo.items():
        if n <= 0:
            continue
        offset_hours = _resolve_offset_hours(GEO_TZ.get(geo, "UTC"), date)
        hourly = hourly_weights_utc(n, offset_hours)
        for utc_hour, count in hourly.items():
            if count <= 0:
                continue
            minutes = jitter_within_hour(count, utc_hour, rng)
            for m in minutes:
                due = dt.datetime.combine(date, dt.time(utc_hour, m),
                                           tzinfo=dt.timezone.utc)
                device = "mobile" if rng.random() < 0.80 else "desktop"
                if device not in devices:
                    device = devices[0]
                jobs.append({"country": geo, "device_type": device,
                             "due_epoch": due.timestamp()})
    return jobs


def commit_plan(campaign: Campaign, *, target_sessions: int,
                 date: dt.date | None = None,
                 queue: JobQueue | None = None,
                 rng: random.Random | None = None) -> int:
    q = queue or JobQueue()
    rows = plan_day(campaign, target_sessions=target_sessions,
                     date=date, rng=rng)
    job_objs = [
        new_job(campaign.id, r["due_epoch"],
                country=r["country"], device_type=r["device_type"])
        for r in rows
    ]
    q.enqueue_many(job_objs)
    return len(job_objs)
