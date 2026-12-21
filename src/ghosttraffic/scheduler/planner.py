from __future__ import annotations

import datetime as dt
import random
from zoneinfo import ZoneInfo

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.scheduler.curve import hourly_weights_utc, jitter_within_hour
from ghosttraffic.scheduler.queue import JobQueue, new_job

GEO_TZ = {
    "US": "America/New_York",
    "GB": "Europe/London",
    "CA": "America/Toronto",
    "AU": "Australia/Sydney",
    "DE": "Europe/Berlin",
}


def plan_day(campaign: Campaign, *, target_sessions: int,
              date: dt.date | None = None,
              rng: random.Random | None = None) -> list[dict]:
    rng = rng or random.Random()
    date = date or dt.date.today()

    geos = campaign.geo_allowlist or ["US"]
    per_geo = {g: target_sessions // len(geos) for g in geos}
    rem = target_sessions - sum(per_geo.values())
    for g in geos[:rem]:
        per_geo[g] += 1

    jobs: list[dict] = []
    for geo, n in per_geo.items():
        tz_name = GEO_TZ.get(geo, "UTC")
        tz = ZoneInfo(tz_name)
        offset_hours = int(
            tz.utcoffset(dt.datetime.combine(date, dt.time(12))).total_seconds() // 3600
        )
        hourly = hourly_weights_utc(n, offset_hours)
        for utc_hour, count in hourly.items():
            if count <= 0:
                continue
            minutes = jitter_within_hour(count, utc_hour, rng)
            for m in minutes:
                due = dt.datetime.combine(date, dt.time(utc_hour, m),
                                           tzinfo=dt.timezone.utc)
                device = "mobile" if rng.random() < 0.80 else "desktop"
                if device not in campaign.device_allowlist:
                    device = campaign.device_allowlist[0]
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
