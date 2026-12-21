from __future__ import annotations

import datetime as dt
import logging

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.scheduler.queue import JobQueue, new_job

log = logging.getLogger(__name__)


def plan_revisits(campaign: Campaign, profile_ids: list[str],
                  *, queue: JobQueue | None = None) -> int:
    """For every day offset in campaign.revisit_schedule_days (e.g. [3, 7]),
    queue a job for each profile at ~same-time + jitter N days from now.
    storage_state persistence makes the profile land back as a returning user."""
    if not campaign.revisit_schedule_days or not profile_ids:
        return 0
    q = queue or JobQueue()
    now = dt.datetime.now(dt.timezone.utc)
    jobs = []
    for pid in profile_ids:
        for days in campaign.revisit_schedule_days:
            due = now + dt.timedelta(days=days,
                                     minutes=((hash(pid) % 180) - 90))
            jobs.append(new_job(campaign.id, due.timestamp(),
                                country=None, device_type=None))
    if jobs:
        q.enqueue_many(jobs)
    return len(jobs)
