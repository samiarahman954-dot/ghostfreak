"""Background cron runner.

Fires maintenance tasks on fixed intervals so chef never has to remember
to click Housekeep, Guard Sweep, or trigger a DB backup. Loops in a
single asyncio task started by the API lifespan when GT_CRON_ENABLED=1
(default). Any task failure flows into the Debug tab via the shared
log/exception handler — one bad run never stops the loop."""
from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass
from typing import Awaitable, Callable

log = logging.getLogger(__name__)


@dataclass
class CronJob:
    name: str
    interval_seconds: int
    fn: Callable[[], Awaitable[None]]
    _last_run: float = 0.0


class CronRunner:
    """Simple priority-less interval scheduler. Fires each job its own
    `interval_seconds` apart, catches any exception per job so one failing
    job cannot stall the others, logs every run."""

    def __init__(self) -> None:
        self.jobs: list[CronJob] = []
        self._task: asyncio.Task | None = None
        self._stop = False

    def register(self, name: str, interval_seconds: int,
                 fn: Callable[[], Awaitable[None]]) -> None:
        self.jobs.append(CronJob(name=name, interval_seconds=interval_seconds,
                                 fn=fn))

    async def start(self) -> None:
        if self._task:
            return
        self._stop = False
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop = True
        if self._task:
            await self._task
            self._task = None

    async def _loop(self) -> None:
        log.info("cron runner started, %d jobs registered",
                 len(self.jobs))
        while not self._stop:
            now = time.time()
            for job in self.jobs:
                if now - job._last_run < job.interval_seconds:
                    continue
                job._last_run = now
                try:
                    log.info("cron: firing %s", job.name)
                    try:
                        from ghosttraffic.obs.debug import activity as _act
                        _act("cron.fire", job=job.name)
                    except Exception:
                        pass
                    await job.fn()
                except Exception as e:
                    log.exception("cron job %s failed: %r", job.name, e)
            await asyncio.sleep(10)


cron = CronRunner()


def is_enabled() -> bool:
    return os.environ.get("GT_CRON_ENABLED", "1") != "0"
