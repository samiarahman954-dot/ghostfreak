"""Adaptive concurrency scaler — v0.12.82 Power Pack.

Watches live RAM headroom and session throughput every N seconds.
Scales worker count UP when RAM free + queue backed up, DOWN when
RAM tight or sessions failing. Removes chef's need to guess the
right concurrency — the app finds it.

Strategy:
  - Every 30s, sample available_mb and queue depth
  - If avail > 2x per_session_mb AND queue > concurrency: scale up 1
  - If avail < per_session_mb OR recent_failure_rate > 0.3: scale down 1
  - Bounded: never below 1, never above governor.hard_cap
  - Hysteresis: wait 2 consecutive triggers before changing to avoid flap
"""
from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ghosttraffic.scheduler.pool import WorkerPool

log = logging.getLogger(__name__)


@dataclass
class ScalerConfig:
    poll_seconds: int = 30
    scale_up_streak: int = 2
    scale_down_streak: int = 2
    min_workers: int = 1
    scale_up_queue_ratio: float = 1.5  # queue must be ≥ 1.5x workers to scale up
    scale_down_failure_rate: float = 0.30
    disabled: bool = False

    @classmethod
    def from_env(cls) -> "ScalerConfig":
        return cls(
            poll_seconds=int(os.environ.get("GT_SCALER_POLL_S", "30")),
            scale_up_streak=int(os.environ.get("GT_SCALER_UP_STREAK", "2")),
            scale_down_streak=int(os.environ.get("GT_SCALER_DOWN_STREAK", "2")),
            disabled=os.environ.get("GT_SCALER_DISABLED", "0") == "1",
        )


class AdaptiveScaler:
    """Runs in the pool's event loop; adjusts pool.concurrency over time."""

    def __init__(self, pool: "WorkerPool", cfg: ScalerConfig | None = None) -> None:
        self.pool = pool
        self.cfg = cfg or ScalerConfig.from_env()
        self._stop = asyncio.Event()
        self._up_streak = 0
        self._down_streak = 0
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        if self.cfg.disabled:
            log.info("adaptive scaler disabled")
            return
        self._task = asyncio.create_task(self._loop())
        log.info("adaptive scaler started (poll=%ds)", self.cfg.poll_seconds)

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try: await self._task
            except (asyncio.CancelledError, Exception): pass

    async def _loop(self) -> None:
        from ghosttraffic.browser.resource_governor import governor
        while not self._stop.is_set():
            try:
                await asyncio.sleep(self.cfg.poll_seconds)
                if self._stop.is_set():
                    break
                self._tick(governor)
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.warning("scaler tick error: %r", e)

    def _tick(self, governor) -> None:
        """Decide whether to scale up/down based on current signals."""
        status = governor.status()
        avail_mb = status.get("available_mb", 0)
        per_session = status.get("per_session_mb", 400)
        hard_cap = status.get("hard_cap", 32)
        current = self.pool.concurrency
        queue_depth = self._queue_depth()
        failure_rate = self._recent_failure_rate()

        # SCALE DOWN conditions (checked first, safety takes priority)
        if avail_mb < per_session:
            self._down_streak += 1
            self._up_streak = 0
            if (self._down_streak >= self.cfg.scale_down_streak
                    and current > self.cfg.min_workers):
                self._apply_scale(current - 1,
                    f"low RAM ({avail_mb}MB < {per_session}MB)")
                return
        elif failure_rate > self.cfg.scale_down_failure_rate:
            self._down_streak += 1
            self._up_streak = 0
            if (self._down_streak >= self.cfg.scale_down_streak
                    and current > self.cfg.min_workers):
                self._apply_scale(current - 1,
                    f"failure rate {failure_rate:.0%}")
                return
        # SCALE UP conditions
        elif (avail_mb > 2 * per_session
                and queue_depth >= int(current * self.cfg.scale_up_queue_ratio)
                and current < hard_cap):
            self._up_streak += 1
            self._down_streak = 0
            if self._up_streak >= self.cfg.scale_up_streak:
                self._apply_scale(current + 1,
                    f"RAM headroom {avail_mb}MB, queue {queue_depth}")
                return
        else:
            # Neutral — decay streaks
            self._up_streak = max(0, self._up_streak - 1)
            self._down_streak = max(0, self._down_streak - 1)

    def _apply_scale(self, new_count: int, reason: str) -> None:
        old = self.pool.concurrency
        self.pool.concurrency = new_count
        self._up_streak = 0
        self._down_streak = 0
        log.info("adaptive scaler: %d → %d workers (%s)",
                 old, new_count, reason)
        # Pool's worker loop reads pool.concurrency each iteration;
        # when new_count > running workers, pool spawns more on next tick.
        # When new_count < running workers, excess workers exit when they
        # see their worker index >= concurrency.
        try:
            self.pool._apply_concurrency_change()
        except (AttributeError, Exception):
            pass  # pool handles the decision itself

    def _queue_depth(self) -> int:
        """Pending jobs awaiting a worker."""
        try:
            stats = self.pool.queue.stats()
            return int(stats.get("pending", 0))
        except (AttributeError, Exception):
            return 0

    def _recent_failure_rate(self) -> float:
        """Failure rate in the last 5 minutes of sessions."""
        try:
            import datetime as dt
            from sqlalchemy import func, select
            from ghosttraffic.db.session import db_session
            from ghosttraffic.db.models import ProfileSession
            since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)
            with db_session() as s:
                total = s.scalar(
                    select(func.count()).select_from(ProfileSession)
                    .where(ProfileSession.started_at >= since)
                ) or 0
                if total < 3:
                    return 0.0  # not enough signal
                failed = s.scalar(
                    select(func.count()).select_from(ProfileSession)
                    .where(ProfileSession.started_at >= since)
                    .where(ProfileSession.outcome != "ok")
                ) or 0
                return failed / total
        except Exception:
            return 0.0
