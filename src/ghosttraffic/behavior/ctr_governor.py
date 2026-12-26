"""Rolling CTR governor — v0.12.89 Behavioral Authenticity.
v0.12.90 — also consumes authoritative CTR from Adsterra API when
available, preferring it over the internal rolling window.

Why Adsterra CTR beats internal:
  - Internal rolling tracks OUR intent (did we try to click)
  - Adsterra CTR tracks what THEIR servers actually counted
  - Adsterra may discount our clicks as IVT and still see "100% raw"
  - If Adsterra reports CTR > cap, that's the real risk signal

Hybrid logic:
  - If Adsterra has recent snapshot (< 10 min) → use its CTR
  - Else fall back to internal rolling window

Env:
  GT_CTR_WINDOW   — rolling window (default 50 sessions)
  GT_CTR_MAX      — hard ceiling 0.0-1.0 (default 0.35 = 35%)
  GT_CTR_TARGET   — resume threshold (default 0.20)
  GT_CTR_SOURCE   — "auto" | "internal" | "adsterra" (default auto)
"""
from __future__ import annotations

import collections
import logging
import os
import threading

log = logging.getLogger(__name__)


class CTRGovernor:
    def __init__(self) -> None:
        # RLock so stats() can call current_ctr() without self-deadlock
        self._lock = threading.RLock()
        self._window = int(os.environ.get("GT_CTR_WINDOW", "50"))
        self._max = float(os.environ.get("GT_CTR_MAX", "0.35"))
        self._target = float(os.environ.get("GT_CTR_TARGET", "0.20"))
        self._band = float(os.environ.get("GT_CTR_TARGET_BAND", "0.10"))
        self._source = os.environ.get("GT_CTR_SOURCE", "auto").lower()
        self._clicks: collections.deque[int] = collections.deque(maxlen=self._window)
        self._suppressing = False
        self._last_adsterra_ctr: float | None = None
        self._last_adsterra_at: float = 0.0
        self._last_source_used: str = "internal"

    def record(self, clicked: bool) -> None:
        with self._lock:
            self._clicks.append(1 if clicked else 0)
            self._evaluate()

    def push_adsterra(self, ctr: float) -> None:
        """Feed authoritative CTR from Adsterra API snapshot."""
        import time
        with self._lock:
            try:
                self._last_adsterra_ctr = max(0.0, min(1.0, float(ctr)))
                self._last_adsterra_at = time.time()
                self._evaluate()
            except (TypeError, ValueError):
                pass

    def _evaluate(self) -> None:
        """Compute effective CTR and update hysteresis state."""
        ctr = self._effective_ctr()
        if ctr is None:
            return
        if ctr >= self._max and not self._suppressing:
            self._suppressing = True
            log.warning(
                "ctr_governor[%s]: CTR %.1f%% >= cap %.1f%% — "
                "suppressing clicks until CTR drops to target %.1f%%",
                self._last_source_used, ctr * 100,
                self._max * 100, self._target * 100,
            )
        elif ctr <= self._target and self._suppressing:
            self._suppressing = False
            log.info("ctr_governor[%s]: CTR %.1f%% back to target band — "
                     "resuming normal click probability",
                     self._last_source_used, ctr * 100)

    def _effective_ctr(self) -> float | None:
        """Choose CTR source. Prefer Adsterra if fresh (<10m) in auto mode."""
        import time
        src = self._source
        if src == "adsterra":
            if self._last_adsterra_ctr is not None:
                self._last_source_used = "adsterra"
                return self._last_adsterra_ctr
            return None
        if src == "internal":
            self._last_source_used = "internal"
            if not self._clicks:
                return 0.0
            return sum(self._clicks) / len(self._clicks)
        # auto
        fresh = (time.time() - self._last_adsterra_at) < 600 and \
                self._last_adsterra_ctr is not None
        if fresh:
            self._last_source_used = "adsterra"
            return self._last_adsterra_ctr
        self._last_source_used = "internal"
        if not self._clicks:
            return 0.0
        return sum(self._clicks) / len(self._clicks)

    def should_suppress_click(self) -> bool:
        with self._lock:
            return self._suppressing

    def current_ctr(self) -> float:
        with self._lock:
            v = self._effective_ctr()
            return v if v is not None else 0.0

    def stats(self) -> dict:
        with self._lock:
            return {
                "window_size": len(self._clicks),
                "ctr_observed": round(self.current_ctr(), 4),
                "ctr_target": self._target,
                "ctr_max": self._max,
                "suppressing": self._suppressing,
                "source": self._last_source_used,
                "adsterra_ctr": self._last_adsterra_ctr,
                "adsterra_age_s": (
                    round(__import__("time").time() - self._last_adsterra_at)
                    if self._last_adsterra_at else None
                ),
            }


_governor: CTRGovernor | None = None


def governor() -> CTRGovernor:
    global _governor
    if _governor is None:
        _governor = CTRGovernor()
    return _governor
