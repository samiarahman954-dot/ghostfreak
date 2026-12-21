"""RAM-aware concurrency governor. The pool asks the governor before spawning
a new worker; the governor says yes/no based on live RAM headroom.

Design for an 8 GB host:
  - OS + background:         ~2.0 GB reserved
  - GhostTraffic API/worker: ~0.3 GB
  - Chromium base + 1 page:  ~0.4 GB (with the ram-saver flags applied)
  - Headroom buffer:         ~0.5 GB (sudden spikes during nav)
  => safe concurrency ≈ (available_ram - 0.5 GB buffer) / 0.4 GB per session

The numbers are tunable from config.ram.* so chef can raise/lower per machine."""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover - psutil ships with pip in default extras
    psutil = None  # type: ignore

log = logging.getLogger(__name__)


@dataclass
class GovernorConfig:
    mode: str = "auto"              # "auto" | "low" | "normal" | "high"
    per_session_mb: int = 400       # expected RSS for one Chromium + one page
    reserve_system_mb: int = 2048   # OS + non-GT processes
    reserve_app_mb: int = 400       # GT API + worker overhead
    safety_buffer_mb: int = 512     # headroom for nav spikes
    hard_cap: int = 32              # never exceed this many sessions
    poll_interval_s: float = 1.5    # how often the pool re-asks

    @classmethod
    def from_env(cls) -> "GovernorConfig":
        def _i(name: str, default: int) -> int:
            try:
                return int(os.environ.get(name, default))
            except ValueError:
                return default

        mode = os.environ.get("GT_RAM_MODE", "auto").lower()
        preset = cls()
        if mode == "low":
            preset.per_session_mb = 300
            preset.safety_buffer_mb = 768
        elif mode == "normal":
            preset.per_session_mb = 400
        elif mode == "high":
            preset.per_session_mb = 600
            preset.safety_buffer_mb = 256
        preset.mode = mode
        preset.per_session_mb = _i("GT_RAM_PER_SESSION_MB", preset.per_session_mb)
        preset.reserve_system_mb = _i("GT_RAM_RESERVE_SYSTEM_MB", preset.reserve_system_mb)
        preset.reserve_app_mb = _i("GT_RAM_RESERVE_APP_MB", preset.reserve_app_mb)
        preset.safety_buffer_mb = _i("GT_RAM_SAFETY_BUFFER_MB", preset.safety_buffer_mb)
        preset.hard_cap = _i("GT_RAM_HARD_CAP", preset.hard_cap)
        return preset


class ResourceGovernor:
    """Thread/coroutine-safe RAM budget; asks it before spawning a new session.

    Not a mutex — the pool is still the authority. This is a soft budget:
    `can_launch()` returns True only when the predicted post-launch footprint
    stays under the limit. `recommended_concurrency()` is a hint for the pool
    at startup."""

    def __init__(self, cfg: GovernorConfig | None = None) -> None:
        self.cfg = cfg or GovernorConfig.from_env()
        self._last_available_mb: int = 0
        self._last_check_at: float = 0.0

    def _available_mb(self) -> int:
        """Available RAM including cache that the kernel can reclaim."""
        now = time.time()
        if psutil is None:
            # Conservative fallback: pretend 2 GB is free.
            self._last_available_mb = 2048
            self._last_check_at = now
            return 2048
        # Cache the read for `poll_interval_s` so a tight loop doesn't hammer
        # /proc/meminfo on every ask.
        if now - self._last_check_at >= self.cfg.poll_interval_s:
            self._last_available_mb = int(psutil.virtual_memory().available // (1024 * 1024))
            self._last_check_at = now
        return self._last_available_mb

    def recommended_concurrency(self) -> int:
        avail = self._available_mb()
        usable = avail - self.cfg.reserve_app_mb - self.cfg.safety_buffer_mb
        # reserve_system_mb is NOT subtracted here because psutil.available
        # already accounts for OS-held memory — subtracting it again would
        # starve healthy hosts.
        if usable <= 0:
            return 1
        n = max(1, usable // max(1, self.cfg.per_session_mb))
        return min(self.cfg.hard_cap, int(n))

    def can_launch(self, inflight: int) -> bool:
        """True if one more session fits under the budget right now."""
        avail = self._available_mb()
        projected_after = avail - self.cfg.per_session_mb
        if projected_after < self.cfg.safety_buffer_mb:
            return False
        if inflight + 1 > self.cfg.hard_cap:
            return False
        return True

    def status(self) -> dict:
        avail = self._available_mb()
        return {
            "mode": self.cfg.mode,
            "available_mb": avail,
            "per_session_mb": self.cfg.per_session_mb,
            "safety_buffer_mb": self.cfg.safety_buffer_mb,
            "recommended_concurrency": self.recommended_concurrency(),
            "hard_cap": self.cfg.hard_cap,
        }


governor = ResourceGovernor()
