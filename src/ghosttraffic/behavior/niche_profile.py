"""Niche-specific behavioral tuning — v0.12.76.

Different niches have different real reading patterns. A finance
reader scrolls slowly, lingers on charts, re-reads paragraphs. A
tech reader scrolls faster, skims code blocks, clicks away quicker.
A news reader reads headlines then scrolls fast.

ML trained on real-site visitor data sees these niche-specific
behaviors. Our one-size-fits-all persona was a cluster signal for
profiles across different sites.

Fix: match dwell + scroll cadence to detected niche.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NicheBehavior:
    """Tuning knobs applied on top of base persona."""
    dwell_multiplier: float          # how much longer than base
    scroll_pause_multiplier: float   # how much longer pauses between
    hover_frequency: float           # 0.0-1.0 prob of hover-wander
    reread_probability: float        # 0.0-1.0 prob of scroll-back


# Niche detection → tuning map.  Keys are substrings that identify
# the niche; order matters (more specific first).
_NICHE_PATTERNS: list[tuple[list[str], NicheBehavior]] = [
    # Finance / investing — careful readers, chart lingering
    (["finance", "invest", "stock", "trading", "crypto", "forex",
      "banking", "loan", "mortgage"],
     NicheBehavior(dwell_multiplier=1.4,
                   scroll_pause_multiplier=1.3,
                   hover_frequency=0.35,
                   reread_probability=0.22)),
    # News / politics — headline scanners, fast scroll
    (["news", "politics", "election", "gov"],
     NicheBehavior(dwell_multiplier=0.75,
                   scroll_pause_multiplier=0.8,
                   hover_frequency=0.10,
                   reread_probability=0.05)),
    # Tech / developer — code-block skimmers, medium pace
    (["tech", "developer", "programming", "code", "github",
      "stackoverflow", "software"],
     NicheBehavior(dwell_multiplier=1.0,
                   scroll_pause_multiplier=0.95,
                   hover_frequency=0.25,
                   reread_probability=0.12)),
    # Shopping / e-commerce — product-card hoverers
    (["shop", "buy", "cart", "product", "price", "deal",
      "amazon", "ebay", "store"],
     NicheBehavior(dwell_multiplier=1.2,
                   scroll_pause_multiplier=1.1,
                   hover_frequency=0.45,
                   reread_probability=0.08)),
    # Entertainment / celebrity — fast skimmers
    (["celebrity", "movie", "music", "entertainment", "gossip"],
     NicheBehavior(dwell_multiplier=0.85,
                   scroll_pause_multiplier=0.85,
                   hover_frequency=0.15,
                   reread_probability=0.04)),
    # Health / medical — careful readers
    (["health", "medical", "doctor", "disease", "treatment",
      "symptom", "diet"],
     NicheBehavior(dwell_multiplier=1.35,
                   scroll_pause_multiplier=1.25,
                   hover_frequency=0.30,
                   reread_probability=0.18)),
]

# Baseline (no niche detected) — neutral
_BASELINE = NicheBehavior(
    dwell_multiplier=1.0,
    scroll_pause_multiplier=1.0,
    hover_frequency=0.20,
    reread_probability=0.10,
)


def detect_niche(url: str, page_title: str = "") -> NicheBehavior:
    """Match URL + title against known niche patterns. Returns
    baseline behavior when nothing matches."""
    haystack = f"{url} {page_title}".lower()
    for keywords, behavior in _NICHE_PATTERNS:
        if any(k in haystack for k in keywords):
            return behavior
    return _BASELINE
