"""Natural background event emission — v0.12.68.

Real browser tabs emit many events a bot session doesn't: visibility
changes when the user alt-tabs, focus/blur pairs, mouse leaves/enters
the window, occasional scroll-triggered arrow-key events. Modern ML
anti-fraud catches sessions whose event-type distribution is lopsided
(only navigation + click, no idle events).

This module fires a background stream of these events during dwell
phases so the tab's event emission distribution looks natural. All
events are synthetic (dispatched via JS) and do NOT trigger real
browser actions — they only make the DOM event stream human-shaped.
"""
from __future__ import annotations

import asyncio
import logging
import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


_BACKGROUND_JS = """
(() => {
  // One-shot idle event burst. Fires a small random mix of events
  // that real tabs emit when the user is present but not clicking.
  const win = window;
  const doc = document;
  const rnd = () => Math.random();
  const choice = (arr) => arr[Math.floor(rnd() * arr.length)];

  // visibilitychange: simulate a quick tab-switch (real alt-tab)
  if (rnd() < 0.35) {
    Object.defineProperty(doc, 'visibilityState', {
      configurable: true, get: () => 'hidden'
    });
    doc.dispatchEvent(new Event('visibilitychange'));
    setTimeout(() => {
      Object.defineProperty(doc, 'visibilityState', {
        configurable: true, get: () => 'visible'
      });
      doc.dispatchEvent(new Event('visibilitychange'));
    }, 400 + rnd() * 2100);
  }

  // blur/focus pair: window loses then regains focus
  if (rnd() < 0.40) {
    win.dispatchEvent(new FocusEvent('blur'));
    setTimeout(() => win.dispatchEvent(new FocusEvent('focus')),
               350 + rnd() * 1800);
  }

  // mouseleave: cursor exits viewport (e.g. user moved to menubar)
  if (rnd() < 0.30) {
    const evt = new MouseEvent('mouseout', {
      bubbles: true, relatedTarget: null,
      clientX: 0, clientY: 0,
    });
    doc.documentElement.dispatchEvent(evt);
    setTimeout(() => {
      const back = new MouseEvent('mouseover', {
        bubbles: true,
        clientX: 100 + Math.random() * 300,
        clientY: 100 + Math.random() * 400,
      });
      doc.documentElement.dispatchEvent(back);
    }, 600 + rnd() * 2400);
  }

  // scroll-direction key (rare) — arrow key press that real readers
  // sometimes use to page down. Real humans still click, but ~5% of
  // sessions include a key press.
  if (rnd() < 0.08) {
    const key = choice(['ArrowDown', 'PageDown', 'End']);
    doc.dispatchEvent(new KeyboardEvent('keydown', {
      key, bubbles: true,
    }));
    setTimeout(() => {
      doc.dispatchEvent(new KeyboardEvent('keyup', {
        key, bubbles: true,
      }));
    }, 80 + rnd() * 120);
  }

  // mousewheel-only (no scroll): the "bumped the mouse" case
  if (rnd() < 0.15) {
    doc.dispatchEvent(new WheelEvent('wheel', {
      bubbles: true, deltaY: 0, deltaX: 0,
    }));
  }
})();
"""


async def emit_background_activity(actor: "Actor",
                                   rng: random.Random | None = None) -> None:
    """Fire one burst of natural idle events on the current page.

    Called periodically during long dwells so the event-emission
    distribution approaches real-user shape. Idempotent, safe to
    call multiple times per session. Silently drops if the page
    is already navigating."""
    rng = rng or random.Random()
    try:
        await actor.page.evaluate(_BACKGROUND_JS)
    except Exception as e:
        log.debug("idle_events: emit skipped: %r", e)


async def background_loop(actor: "Actor", duration_s: float,
                          rng: random.Random | None = None) -> None:
    """Run a background idle-event emitter for the given duration.

    Fires bursts at 45-180s intervals (matching real human idle
    cadence from UX research). Returns when duration elapses or
    the task is cancelled.

    Use as a parallel task alongside the main dwell/read loop:

        task = asyncio.create_task(background_loop(actor, 120))
        try:
            await do_dwell(actor, 120)
        finally:
            task.cancel()
    """
    rng = rng or random.Random()
    elapsed = 0.0
    long_hidden_fired = False
    while elapsed < duration_s:
        gap = rng.uniform(45.0, 180.0)
        if elapsed + gap > duration_s:
            return
        try:
            await asyncio.sleep(gap)
        except asyncio.CancelledError:
            return
        elapsed += gap
        # v0.12.71 — once per session (20% chance), fire an EXTENDED
        # tab-hidden period (5-30s). Brief 400-2500ms flickers alone
        # look suspicious — real users leave tabs idle for minutes.
        # rAF cadence drops to 1Hz when hidden, matching real Chrome.
        # Only fire once per session to avoid screen flicker overload.
        if (not long_hidden_fired
                and duration_s - elapsed > 30
                and rng.random() < 0.20):
            long_hidden_fired = True
            try:
                await _emit_long_hidden(actor, rng.uniform(5.0, 30.0))
            except Exception:
                pass
        await emit_background_activity(actor, rng=rng)


_LONG_HIDDEN_JS = """
([durMs]) => {
  // Mark the document hidden; schedule a restore.
  try {
    Object.defineProperty(document, 'visibilityState', {
      configurable: true, get: () => 'hidden'
    });
    Object.defineProperty(document, 'hidden', {
      configurable: true, get: () => true
    });
    document.dispatchEvent(new Event('visibilitychange'));
    // Browser normally throttles rAF to 1Hz when hidden.
    // We can't actually throttle Chromium's rAF from here, but we
    // CAN emit a 'freeze' event (Chrome page lifecycle API) which
    // real backgrounded tabs fire after ~5min. For shorter hides,
    // just the visibility change + blur is enough signal.
    window.dispatchEvent(new FocusEvent('blur'));
    setTimeout(() => {
      try {
        Object.defineProperty(document, 'visibilityState', {
          configurable: true, get: () => 'visible'
        });
        Object.defineProperty(document, 'hidden', {
          configurable: true, get: () => false
        });
        document.dispatchEvent(new Event('visibilitychange'));
        window.dispatchEvent(new FocusEvent('focus'));
      } catch(e){}
    }, durMs);
  } catch(e){}
}
"""


async def _emit_long_hidden(actor: "Actor", duration_s: float) -> None:
    """Hide the tab for `duration_s`. Fires visibilitychange hidden
    + blur, then after the delay fires visible + focus. Real users
    leaving a tab idle look exactly like this."""
    try:
        await actor.page.evaluate(_LONG_HIDDEN_JS, [int(duration_s * 1000)])
        # Pause the Python side too so no synthetic events fire during
        # the "hidden" window (real backgrounded tabs are quiet).
        await asyncio.sleep(duration_s + 0.2)
    except Exception:
        pass
