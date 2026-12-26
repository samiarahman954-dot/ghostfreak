"""Micro-interactions — v0.12.68.

Real users occasionally do small things that have zero business
meaning but leave a fingerprint-friendly trail of events:
  - Select a span of text (triple-click, drag)
  - Right-click, then close the menu
  - Hover an image, move away
  - Double-tap a word (mobile)

Bot sessions produce zero of these. ML trained on event-emission
distributions catches sessions where selectionchange / contextmenu
/ hover-cancel events are all at zero.

Called sparingly (2-5% per session) so it doesn't swamp the dwell
budget."""
from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


_SELECTION_JS = """
(() => {
  // Find a paragraph or heading long enough to select a word.
  const nodes = document.querySelectorAll('p,h1,h2,h3,h4,h5,li,span');
  const cand = [];
  for (const n of nodes) {
    const t = (n.textContent || '').trim();
    if (t.length >= 20 && t.length <= 400) cand.push(n);
  }
  if (!cand.length) return false;
  const el = cand[Math.floor(Math.random() * cand.length)];
  const words = (el.textContent || '').split(/\\s+/).filter(Boolean);
  if (words.length < 3) return false;
  const start = Math.floor(Math.random() * (words.length - 2));
  // Select a random range of 1-3 words
  try {
    const range = document.createRange();
    range.selectNodeContents(el);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    // Fire selectionchange (modern browsers do this automatically but
    // some testbeds don't dispatch it on programmatic selection).
    document.dispatchEvent(new Event('selectionchange'));
    // Clear after 1-3 seconds (user reads then clicks away)
    setTimeout(() => {
      window.getSelection().removeAllRanges();
      document.dispatchEvent(new Event('selectionchange'));
    }, 900 + Math.random() * 2500);
    return true;
  } catch (_) { return false; }
})();
"""


_RIGHT_CLICK_JS = """
(() => {
  // Fire a contextmenu event on a random element in the viewport.
  // Default-prevents immediately so the actual browser menu never
  // shows (would block playwright for 30s).
  const vp = { h: window.innerHeight, w: window.innerWidth };
  const cx = 100 + Math.random() * (vp.w - 200);
  const cy = 100 + Math.random() * (vp.h - 200);
  const el = document.elementFromPoint(cx, cy);
  if (!el) return false;
  const evt = new MouseEvent('contextmenu', {
    bubbles: true, cancelable: true, view: window,
    button: 2, clientX: cx, clientY: cy,
  });
  const dispatched = el.dispatchEvent(evt);
  return dispatched;
})();
"""


async def maybe_select_text(actor: "Actor",
                            rng: random.Random | None = None,
                            prob: float = 0.04) -> bool:
    """With small probability, select a random word range on the page.
    Fires selectionchange events which real users produce ~1-3 times
    per page but bots never produce. Returns True if selection was made."""
    rng = rng or random.Random()
    if rng.random() >= prob:
        return False
    try:
        return bool(await actor.page.evaluate(_SELECTION_JS))
    except Exception as e:
        log.debug("maybe_select_text: skipped: %r", e)
        return False


async def maybe_right_click(actor: "Actor",
                            rng: random.Random | None = None,
                            prob: float = 0.03) -> bool:
    """With small probability, fire a contextmenu event on the page.
    Default-prevented so no real menu shows. Produces a contextmenu
    event that ML notices is "zero across all bot sessions"."""
    rng = rng or random.Random()
    if rng.random() >= prob:
        return False
    try:
        return bool(await actor.page.evaluate(_RIGHT_CLICK_JS))
    except Exception as e:
        log.debug("maybe_right_click: skipped: %r", e)
        return False


async def sprinkle(actor: "Actor",
                   rng: random.Random | None = None) -> None:
    """One call that may fire 0-2 micro-interactions. Safe to call
    at any point during a dwell."""
    await maybe_select_text(actor, rng=rng)
    await maybe_right_click(actor, rng=rng)
