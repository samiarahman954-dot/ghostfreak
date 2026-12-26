"""Per-profile motor baseline — v0.12.68 session-graph breaker.

Modern anti-fraud ML groups traffic by hidden behavioral correlations.
Even if each individual session looks human, 1000 sessions from one
operator share statistical signatures:
  - mean click latency within ±5ms across all sessions
  - scroll velocity distribution identical
  - mouse acceleration curve identical

The fix: each profile gets a stable, deterministic motor baseline
(derived by hashing the profile id, so no DB schema change needed).
Different profiles land on different baselines, so cross-session
clustering cannot find one "signature" shared by many sessions.

Baselines persist across sessions for the SAME profile (real humans
have stable motor habits) but differ WIDELY between profiles.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class MotorBaseline:
    """Per-profile stable motor baselines. All units named below."""
    click_latency_mu_ms: float      # mean eye-to-hand click delay
    click_latency_sigma_ms: float   # stdev of that latency
    scroll_momentum_bias: float     # 0.85-1.25, flick aggressiveness
    scroll_pause_bias: float        # 0.80-1.30, pauses between reads
    decision_latency_mu_ms: float   # extra delay at CTA before click
    double_click_prob: float        # some users misclick more
    # v0.12.70 — keystroke rhythm per profile
    key_dwell_mu_ms: float          # key-down to key-up time
    key_dwell_sigma_ms: float
    key_flight_mu_ms: float         # key-up to next key-down time
    key_flight_sigma_ms: float
    # v0.12.70 — mouse jitter (muscle tremor) per profile
    mouse_tremor_amplitude_px: float   # 0.3-1.4 px, finger shake radius
    mouse_tremor_hz: float             # 2-8 Hz, real muscle tremor band


def for_profile(profile_id) -> MotorBaseline:
    """Return the stable baseline for a profile id. Deterministic:
    the same id always gives the same baseline across restarts.

    v0.12.80: coerce to str so UUID, bytes, or other id types work."""
    # SHA-256 for stable per-id randomness. Use byte slices as integers
    # to derive each parameter from a disjoint byte range.
    h = hashlib.sha256(str(profile_id).encode("utf-8")).digest()
    def _u(start: int, end: int) -> float:
        """Uniform in [0, 1) from a 2-byte slice."""
        return int.from_bytes(h[start:end], "big") / float(2 ** ((end - start) * 8))

    # click latency: mean 180-520ms, stdev 30-90ms (per-profile fixed)
    click_mu = 180.0 + _u(0, 2) * 340.0
    click_sigma = 30.0 + _u(2, 4) * 60.0

    # scroll momentum: real humans' flick aggressiveness varies by habit.
    # Light user 0.85, heavy user 1.25. Multiplied by base impulse.
    scroll_momentum = 0.85 + _u(4, 6) * 0.40

    # scroll pause between reads: some read fast, some slow. 0.80-1.30.
    scroll_pause = 0.80 + _u(6, 8) * 0.50

    # decision latency at CTA: extra pause while deciding to click
    # (above basic eye-to-hand). 80-300ms per-profile baseline.
    decision_mu = 80.0 + _u(8, 10) * 220.0

    # Double-click misfire rate: most users 0.5-1%, a few clumsy 3-5%.
    double_click = 0.005 + _u(10, 12) * 0.045

    # v0.12.70 — keystroke dwell: real touch-type 80-140ms, hunt-and-peck 120-220ms
    key_dwell_mu = 80.0 + _u(12, 14) * 140.0
    key_dwell_sigma = 15.0 + _u(14, 16) * 30.0

    # Keystroke flight (time between keys): fast typist 70-120ms,
    # slow 150-280ms. Longer flights also mean bigger stdev.
    key_flight_mu = 70.0 + _u(16, 18) * 210.0
    key_flight_sigma = 20.0 + _u(18, 20) * 60.0

    # Mouse tremor amplitude (real muscle shake): 0.3-1.4 px per sample,
    # tremor frequency 2-8 Hz (physiological band).
    tremor_amp = 0.3 + _u(20, 22) * 1.1
    tremor_hz = 2.0 + _u(22, 24) * 6.0

    return MotorBaseline(
        click_latency_mu_ms=click_mu,
        click_latency_sigma_ms=click_sigma,
        scroll_momentum_bias=scroll_momentum,
        scroll_pause_bias=scroll_pause,
        decision_latency_mu_ms=decision_mu,
        double_click_prob=double_click,
        key_dwell_mu_ms=key_dwell_mu,
        key_dwell_sigma_ms=key_dwell_sigma,
        key_flight_mu_ms=key_flight_mu,
        key_flight_sigma_ms=key_flight_sigma,
        mouse_tremor_amplitude_px=tremor_amp,
        mouse_tremor_hz=tremor_hz,
    )
