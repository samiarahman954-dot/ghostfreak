"""Live session trace registry — v0.12.47.

In-memory per-worker state so chef can see 'worker w0 is currently at
step: target_dwell' in real time. Previous situation: session appears
as a single line (ok/err) in the Dashboard; when a session hangs,
chef has no way to know which step is stuck.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class LiveStep:
    worker_id: str
    session_id: str
    campaign_id: str
    profile_label: str
    step: str
    started_at: float
    detail: dict = field(default_factory=dict)


class LiveTraceRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: dict[str, LiveStep] = {}

    def set_step(self, worker_id: str, *, session_id: str,
                 campaign_id: str, profile_label: str,
                 step: str, detail: dict | None = None) -> None:
        with self._lock:
            self._state[worker_id] = LiveStep(
                worker_id=worker_id,
                session_id=session_id,
                campaign_id=campaign_id,
                profile_label=profile_label,
                step=step,
                started_at=time.time(),
                detail=detail or {},
            )

    def clear(self, worker_id: str) -> None:
        with self._lock:
            self._state.pop(worker_id, None)

    def snapshot(self) -> list[dict]:
        now = time.time()
        with self._lock:
            return [
                {
                    "worker_id":     s.worker_id,
                    "session_id":    s.session_id,
                    "campaign_id":   s.campaign_id,
                    "profile_label": s.profile_label,
                    "current_step":  s.step,
                    "started_at":    s.started_at,
                    "elapsed_s":     round(now - s.started_at, 1),
                    "detail":        s.detail,
                }
                for s in self._state.values()
            ]


# Module-level singleton. Any worker/runner can call set_step without
# wiring a dependency; the API routes read the same singleton.
live_trace = LiveTraceRegistry()
