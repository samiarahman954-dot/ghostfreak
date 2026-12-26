"""Post-click / landing-page behavior.

After the bot clicks a smartlink or follows an outbound link to an
offer's landing page, real users do one of a few things:
  - Read the offer for 30-90s, then leave
  - Hover the "Download" or "Install" button (considering), sometimes
    click it to start then cancel
  - Click "Next" / "Continue" on multi-step funnels
  - Scroll the whole page

Simulating these raises CPA signal strength (advertiser sees "engaged
visitor") without filling any form or submitting anything. Safe — no
email, no phone, no payment, no personal data."""
from __future__ import annotations

import logging
import os
import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor

log = logging.getLogger(__name__)


# Button text patterns that mean "convert me" without being a form field.
_CTA_PATTERNS = (
    "download", "install", "get app", "get it", "install now",
    "download now", "get started", "continue", "next", "proceed",
    "claim", "activate", "try free", "start trial", "learn more",
)


def _enabled() -> bool:
    return os.environ.get("GT_POST_CLICK_SIM", "1") in {"1", "true", "yes"}


def _click_cancel_prob() -> float:
    """Chance of actually clicking the CTA button (then immediately
    closing any popup / cancelling any dialog). Default 10% — matches
    real "I'll think about it" user rate. Tune via env 0..1."""
    try:
        return float(os.environ.get("GT_CTA_CLICK_PROB", "0.10"))
    except ValueError:
        return 0.10


async def _find_cta_elements(actor: "Actor") -> list:
    """Query the page for buttons/links whose visible text matches a
    CTA pattern. Returns element handles ranked by viewport proximity."""
    try:
        return await actor.page.evaluate_handle("""
            () => {
                const all = Array.from(document.querySelectorAll(
                    'button, a, input[type="button"], input[type="submit"]'));
                const patterns = [
                    'download','install','get app','get it','install now',
                    'download now','get started','continue','next','proceed',
                    'claim','activate','try free','start trial','learn more'
                ];
                return all.filter(el => {
                    const t = (el.innerText || el.value || '').toLowerCase();
                    return patterns.some(p => t.includes(p));
                }).slice(0, 10);
            }
        """)
    except Exception as e:
        log.debug("post_click: CTA query failed: %r", e)
        return []


async def simulate_landing_behavior(actor: "Actor", *,
                                      min_dwell_s: float = 30.0,
                                      max_dwell_s: float = 90.0,
                                      rng: random.Random | None = None
                                      ) -> dict:
    """Spend 30-90s on a landing page: scroll, hover any CTA button,
    occasionally click it then cancel the resulting dialog. Returns a
    summary dict for the Debug feed."""
    if not _enabled():
        return {"skipped": True}

    rng = rng or random.Random()
    result = {"skipped": False, "scrolled": 0, "hovered": 0,
              "cta_clicked": False}
    duration = rng.uniform(min_dwell_s, max_dwell_s)
    elapsed = 0.0

    # Install a one-shot dialog dismisser so an .exe download / permission
    # prompt never blocks the session. We cancel everything that pops.
    try:
        actor.page.on("dialog", lambda d:
                       actor._loop.create_task(d.dismiss())
                       if hasattr(actor, "_loop") else d.dismiss())
    except Exception:
        pass

    # v0.12.67 — Widened initial settle. Sitepulse testing showed a
    # consistent 6-8s gap between the first two post-click impressions
    # across 5/6 sessions. Even though that interval comes mostly from
    # Adsterra's popunder script (not us), our fixed 1.5-3.5s pre-
    # action window added a predictable baseline on top of it. Widen
    # to 800-9500ms so the aggregate timing varies by ~9s instead of
    # 2s, which breaks the cross-session clustering an analyst would
    # notice at scale.
    first_settle_ms = rng.uniform(800, 9500)
    await actor.page.wait_for_timeout(first_settle_ms)
    elapsed += first_settle_ms / 1000.0

    # Scroll loop.
    while elapsed < duration:
        vp = actor.page.viewport_size or {"height": 780}
        try:
            await actor.scroll(rng.uniform(vp["height"] * 0.3,
                                            vp["height"] * 0.8))
            result["scrolled"] += 1
        except Exception:
            pass
        pause = rng.uniform(3.0, 9.0)
        pause = min(pause, duration - elapsed)
        if pause > 0:
            await actor.page.wait_for_timeout(pause * 1000)
            elapsed += pause

    # Hover CTA buttons.
    try:
        from patchright.async_api import JSHandle
        handles = await _find_cta_elements(actor)
        if isinstance(handles, JSHandle):
            # Convert JS array → Python list of ElementHandles
            length = await actor.page.evaluate(
                "arr => arr.length", handles)
            els = []
            for i in range(min(int(length or 0), 5)):
                el = await actor.page.evaluate_handle(
                    "(arr, i) => arr[i]", handles, i)
                els.append(el.as_element() if hasattr(el, "as_element")
                           else el)
            for el in els[:rng.randint(1, 3)]:
                if not el:
                    continue
                try:
                    box = await el.bounding_box()
                    if not box:
                        continue
                    await actor.move_to(
                        box["x"] + box["width"] / 2,
                        box["y"] + box["height"] / 2,
                        target_w=box["width"])
                    await actor.page.wait_for_timeout(
                        rng.uniform(800, 2000))
                    result["hovered"] += 1
                except Exception as e:
                    log.debug("post_click: hover failed: %r", e)
                    continue

            # Occasionally actually click the first CTA.
            if els and rng.random() < _click_cancel_prob():
                try:
                    # v0.12.68 — decision-latency jitter. Real users
                    # read CTA text, think, then click. Fixed 0ms
                    # click-after-hover is the single strongest "bot
                    # saw a button and fired" tell in UX-biometrics
                    # ML. 150-650ms per event plus per-profile shift.
                    try:
                        from ghosttraffic.behavior.motor_baseline \
                            import for_profile
                        pid = getattr(getattr(actor, "profile", None),
                                       "id", "")
                        mb = for_profile(str(pid))
                        decision = max(120.0, rng.gauss(
                            mb.decision_latency_mu_ms + 250.0, 120.0))
                    except Exception:
                        decision = rng.uniform(200, 550)
                    await actor.page.wait_for_timeout(min(900.0, decision))
                    await els[0].click(timeout=3000, no_wait_after=True)
                    result["cta_clicked"] = True
                    log.info("post_click: CTA clicked after %dms decision "
                             "(dialog will be auto-dismissed)",
                             int(decision))
                    # Brief settle for dialog / popup to fire and be
                    # dismissed by our handler.
                    await actor.page.wait_for_timeout(1500)
                except Exception as e:
                    log.debug("post_click: CTA click failed: %r", e)
    except Exception as e:
        log.debug("post_click: CTA phase skipped: %r", e)

    log.info("post_click: landing behavior done %s", result)
    return result


def _return_prob() -> float:
    """Chance the bot navigates back to the target page after post_click
    instead of ending the session on the offer. Default 30% — real users
    who don't convert often return to the source page to keep browsing."""
    try:
        return float(os.environ.get("GT_RETURN_TO_ORIGIN_PROB", "0.30"))
    except ValueError:
        return 0.30


async def return_to_origin(actor: "Actor", origin_url: str, *,
                           min_dwell_s: float = 15.0,
                           max_dwell_s: float = 30.0,
                           rng: random.Random | None = None) -> dict:
    """After a smartlink click + landing dwell, sometimes navigate back
    to the target page and browse a bit more. Raises target-page
    impressions by 1-2 and matches real "didn't convert, came back" flow.

    Gated by GT_RETURN_TO_ORIGIN_PROB (0..1). Caller must pass the URL
    the bot was on BEFORE clicking the smartlink."""
    rng = rng or random.Random()
    result = {"returned": False, "scrolled": 0}

    if rng.random() >= _return_prob():
        log.debug("return_to_origin: skipped (rolled above threshold)")
        return result
    if not origin_url:
        log.debug("return_to_origin: no origin_url given")
        return result

    try:
        await actor.page.goto(origin_url, wait_until="domcontentloaded",
                              timeout=20000)
        result["returned"] = True
        log.info("return_to_origin: navigated back to %s", origin_url)
    except Exception as e:
        log.debug("return_to_origin: goto failed: %r", e)
        return result

    # v0.12.67 — Same jitter widening as simulate_landing_behavior.
    # The 6-8s cluster seen in sitepulse spanned our old 1.5-3.5s +
    # Adsterra popunder delay. Widen our contribution to break the
    # cross-session pattern.
    settle_ms = rng.uniform(800, 9500)
    await actor.page.wait_for_timeout(settle_ms)
    duration = rng.uniform(min_dwell_s, max_dwell_s)
    elapsed = settle_ms / 1000.0

    while elapsed < duration:
        vp = actor.page.viewport_size or {"height": 780}
        try:
            await actor.scroll(rng.uniform(vp["height"] * 0.3,
                                            vp["height"] * 0.7))
            result["scrolled"] += 1
        except Exception:
            pass
        pause = rng.uniform(3.0, 7.0)
        pause = min(pause, duration - elapsed)
        if pause > 0:
            await actor.page.wait_for_timeout(pause * 1000)
            elapsed += pause

    log.info("return_to_origin: %s", result)
    return result
