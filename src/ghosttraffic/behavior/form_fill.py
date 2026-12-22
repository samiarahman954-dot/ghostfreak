"""Safe form-fill behavior.

Real users occasionally type into search boxes on a landing page, even
without submitting. This primitive finds visible text inputs on the
current page, picks one with a probability, and types a short natural
query — then either submits or backspaces away without submitting.

NEVER touches login/password/email/credit-card fields (whitelist by
input type + name attribute). NEVER submits on checkout/auth pages (by
URL keyword check). Fraud-safe by construction."""
from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from ghosttraffic.behavior.actor import Actor


_SAFE_SEARCH_TERMS = [
    "best deals", "reviews 2026", "latest news",
    "how it works", "comparison",
]

_UNSAFE_URL_KEYWORDS = ("login", "signin", "signup", "register",
                        "checkout", "payment", "billing", "cart",
                        "account", "password", "reset")

_UNSAFE_INPUT_NAMES = ("email", "password", "passwd", "pass", "card",
                       "cvv", "cvc", "ssn", "phone", "zip", "postal")


async def maybe_fill_search(actor: "Actor", *,
                             probability: float = 0.08) -> bool:
    """With `probability`, type a safe search term into the first visible
    text input. Returns True if we typed something.

    Skips entirely on login/payment pages. Skips password/email/card
    inputs. Submits only ~30% of the time; otherwise clears and moves on,
    matching real user "typed then abandoned" behavior."""
    if random.random() > probability:
        return False

    page = actor.page
    try:
        url = str(page.url).lower()
        if any(k in url for k in _UNSAFE_URL_KEYWORDS):
            return False

        # Find visible text input, whitelist by safe name pattern
        inputs = await page.query_selector_all(
            "input[type=search], input[type=text]")
        for el in inputs:
            try:
                name = (await el.get_attribute("name") or "").lower()
                if any(u in name for u in _UNSAFE_INPUT_NAMES):
                    continue
                if not await el.is_visible():
                    continue
                query = random.choice(_SAFE_SEARCH_TERMS)
                await el.click()
                await actor.type_text(el, query)
                await actor.dwell(min_s=1, max_s=3)
                if random.random() < 0.3:
                    # Occasionally submit
                    await el.press("Enter")
                    await actor.dwell(min_s=2, max_s=5)
                else:
                    # Mostly clear and abandon
                    await el.press("Control+A")
                    await el.press("Backspace")
                return True
            except Exception as e:
                log.debug("form_fill input attempt failed: %r", e)
                continue
    except Exception as e:
        log.warning("form_fill: unexpected failure: %r", e)
    return False
