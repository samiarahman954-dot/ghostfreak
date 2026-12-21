from __future__ import annotations

import random


SAFE_HOVER_SELECTORS = (
    "article p", "article h2", "article h3",
    "main p", "main h2", "main h3",
    "section p", ".content p",
)


def pick_hover_target(rng: random.Random) -> str:
    """For view-only mode: never hover over interactive elements. Pick from
    text-only selectors so the actor can still produce mouse-noise without
    bumping any href/CTA."""
    return rng.choice(SAFE_HOVER_SELECTORS)
