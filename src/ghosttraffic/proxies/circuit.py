from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class CircuitState:
    ok: int = 0
    err: int = 0
    opened_at: float = 0.0
    cooldown_seconds: float = 0.0
    # v0.12.107 — a probing flag so only ONE caller is admitted during
    # the half-open window. Earlier builds returned True unconditionally
    # once cooldown expired, so a concurrency=N pool fired N probes at
    # the same time and a single failure could triple the cooldown.
    probing: bool = False


class CircuitBreaker:
    """One state per (provider, country). Opens after `window` samples when
    err/(ok+err) exceeds `error_threshold`, then stays open for `cooldown_seconds`.
    Half-open probing after cooldown: first success closes, first failure
    re-opens with 2× cooldown."""

    def __init__(self, *, window: int = 10,
                 error_threshold: float = 0.5,
                 base_cooldown: float = 300.0,
                 max_cooldown: float = 3600.0) -> None:
        self.window = window
        self.error_threshold = error_threshold
        self.base_cooldown = base_cooldown
        self.max_cooldown = max_cooldown
        self._states: dict[str, CircuitState] = {}

    def _key(self, provider: str, country: str) -> str:
        return f"{provider}:{country.upper()}"

    def _state(self, provider: str, country: str) -> CircuitState:
        return self._states.setdefault(self._key(provider, country),
                                       CircuitState())

    def allow(self, provider: str, country: str) -> bool:
        st = self._state(provider, country)
        if st.opened_at == 0.0:
            return True
        # Still in cooldown → blocked.
        if time.time() - st.opened_at < st.cooldown_seconds:
            return False
        # Half-open window reached. Admit exactly ONE prober; others
        # bounce until record() clears or re-opens the circuit.
        if st.probing:
            return False
        st.probing = True
        return True

    def record(self, provider: str, country: str, ok: bool) -> None:
        st = self._state(provider, country)
        was_open = st.opened_at > 0.0
        was_probing = st.probing

        if ok:
            st.ok += 1
            if was_open:
                # probe success — close
                st.opened_at = 0.0
                st.cooldown_seconds = 0.0
                st.probing = False
                st.ok = 1
                st.err = 0
            return

        st.err += 1
        if was_open:
            # probe failure — re-open with doubled cooldown
            st.cooldown_seconds = min(self.max_cooldown,
                                      max(self.base_cooldown,
                                          st.cooldown_seconds * 2))
            st.opened_at = time.time()
            st.probing = False
            return
        # (unreachable now that was_probing is only true in the branch
        # above, but kept as a guard for future refactors.)
        _ = was_probing

        total = st.ok + st.err
        if total >= self.window:
            ratio = st.err / total
            if ratio >= self.error_threshold:
                st.opened_at = time.time()
                st.cooldown_seconds = self.base_cooldown
            # roll the window either way
            st.ok = int(st.ok * 0.5)
            st.err = int(st.err * 0.5)

    def status(self) -> dict[str, dict]:
        now = time.time()
        out: dict[str, dict] = {}
        for k, st in self._states.items():
            remaining = max(0.0, st.cooldown_seconds - (now - st.opened_at)) \
                        if st.opened_at else 0.0
            out[k] = {
                "ok": st.ok, "err": st.err,
                "open": st.opened_at > 0.0,
                "cooldown_s": round(remaining, 1),
            }
        return out


breaker = CircuitBreaker()
