from __future__ import annotations

import asyncio
import logging
import signal
import time

from ghosttraffic.browser.resource_governor import governor
from ghosttraffic.obs.metrics_prom import prom
from ghosttraffic.scheduler.queue import JobQueue
from ghosttraffic.scheduler.worker import Worker

log = logging.getLogger(__name__)


class WorkerPool:
    def __init__(self, concurrency: int | str = "auto", headless: bool = True,
                 poll_interval: float = 2.0) -> None:
        # concurrency="auto" (or 0) → let the governor pick. The pool clamps
        # to the governor's `hard_cap` either way so chef can't ask for more
        # workers than the machine survives.
        if concurrency in ("auto", 0, None):
            self.concurrency = max(1, governor.recommended_concurrency())
            log.info("concurrency=auto resolved to %d (available=%d MB, "
                     "per_session=%d MB)",
                     self.concurrency, governor.status()["available_mb"],
                     governor.cfg.per_session_mb)
        else:
            self.concurrency = min(int(concurrency), governor.cfg.hard_cap)
        self.headless = headless
        self.poll = poll_interval
        self.queue = JobQueue()
        self._stop = asyncio.Event()
        self._inflight = 0

    def _install_signal_handlers(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self._stop.set)
            except (NotImplementedError, RuntimeError):
                pass

    async def _worker_loop(self, i: int) -> None:
        w = Worker(worker_id=f"w{i}", headless=self.headless)
        log.info("worker %s started", w.id)
        while not self._stop.is_set():
            # RAM admission: if headroom is tight right now, back off and
            # retry; the governor caches the read so this is cheap.
            if not governor.can_launch(self._inflight):
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll)
                except asyncio.TimeoutError:
                    pass
                continue
            job = self.queue.pop_due()
            if not job:
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll)
                except asyncio.TimeoutError:
                    pass
                continue
            self._inflight += 1
            start = time.time()
            ok = False
            try:
                ok = await w.run_one(job)
            except Exception as e:
                log.exception("job crash: %r", e)
            finally:
                self._inflight = max(0, self._inflight - 1)
                self.queue.ack(job, success=ok)
                prom.inc("gt_jobs_completed_total",
                          {"outcome": "ok" if ok else "err"})
                log.info("worker=%s job=%s ok=%s %.1fs",
                         w.id, job.id, ok, time.time() - start)

    async def run(self) -> None:
        self._install_signal_handlers()
        reclaimer = asyncio.create_task(self._reclaimer())
        gauges = asyncio.create_task(self._gauges())
        workers = [asyncio.create_task(self._worker_loop(i))
                   for i in range(self.concurrency)]
        await self._stop.wait()
        log.info("shutdown requested; draining workers ...")
        for t in workers:
            t.cancel()
        reclaimer.cancel()
        gauges.cancel()
        for t in workers + [reclaimer, gauges]:
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass

    async def _reclaimer(self) -> None:
        while not self._stop.is_set():
            try:
                reclaimed = self.queue.reclaim_stale()
                if reclaimed:
                    log.info("reclaimed %d stale jobs", reclaimed)
            except Exception as e:
                log.warning("reclaimer: %r", e)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=60)
            except asyncio.TimeoutError:
                pass

    async def _gauges(self) -> None:
        prom.register("gt_ram_available_mb", "gauge",
                       "Available RAM in MB (governor reading)")
        prom.register("gt_ram_recommended_concurrency", "gauge",
                       "Governor's recommended concurrency")
        prom.register("gt_inflight_sessions", "gauge",
                       "Sessions currently running")
        while not self._stop.is_set():
            try:
                st = self.queue.stats()
                prom.set_gauge("gt_queue_pending", float(st.get("pending", 0)))
                prom.set_gauge("gt_queue_inflight", float(st.get("inflight", 0)))
                gs = governor.status()
                prom.set_gauge("gt_ram_available_mb", float(gs["available_mb"]))
                prom.set_gauge("gt_ram_recommended_concurrency",
                                float(gs["recommended_concurrency"]))
                prom.set_gauge("gt_inflight_sessions", float(self._inflight))
            except Exception:
                pass
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=10)
            except asyncio.TimeoutError:
                pass
