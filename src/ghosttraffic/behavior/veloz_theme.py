"""v0.12.104 — Veloz WordPress theme specific knowledge.

Chef uses the Veloz theme for their monetized sites (cyberanowar.xyz,
lemoratex.com, etc). From studying the theme source, we know EXACTLY:

Ad slot positions (every one wraps as <div class="slot slot-{id}" data-slot="{id}">):
  header         — Right under site header (every page)
  in_article     — Inside post content, repeats per paragraph rule
  after_article  — After single post text
  sidebar_top    — Top of sidebar (desktop only)
  sidebar_sticky — Sticky sidebar bottom
  in_feed        — Between post cards on home / category
  anchor         — Sticky bottom bar (every page, has close button)
  footer         — Above site footer
  manual         — Where chef puts [veloz_ad] shortcode

Each slot contains:
  <template data-for="d" data-w="X" data-h="Y">AD_CODE</template>  — desktop
  <template data-for="m">AD_CODE</template>                         — mobile
  <div class="slot-box"></div>                                       — fills here

Veloz main.js `fill()` creates:
  <iframe srcdoc="<ad_script>">  — inside .slot-box

Interactive elements (what humans click):
  .card-img a, .card-title a   — post navigation
  .hero-title a                 — featured post
  .smartlink .button[href]      — Download button (Smartlink!)
  .slot-anchor [data-slot-close] — close anchor bar
  .btn-icon[data-toggle=site-search] — search
  .pagination a                 — page navigation

This module exposes:
  is_veloz_site(page) — check if current page is Veloz-themed
  VELOZ_AD_SLOT_IDS   — all 9 slot IDs
  VELOZ_CLICKABLES    — selector list of click-worthy elements
"""
from __future__ import annotations
from typing import Any

VELOZ_AD_SLOT_IDS = (
    "header",
    "in_article",
    "after_article",
    "sidebar_top",
    "sidebar_sticky",
    "in_feed",
    "anchor",
    "footer",
    "manual",
)

# Selectors for ad wrappers (whether filled or not)
VELOZ_SLOT_SELECTORS = (
    '.slot[data-slot]',
    '.slot-box',
    '[data-slot]',
)

# Interactive elements safe to click (navigation / monetized links)
VELOZ_CLICKABLES = (
    '.card-title a[href]',      # post title link
    '.card-img a[href]',         # post image link
    '.hero-title a[href]',       # featured post title
    '.smartlink a.button',       # Smartlink download button — monetized!
    '.site-nav a[href]',         # main menu
    '.cat',                       # category link
)

# Selectors for monetized click targets specifically (Smartlink buttons)
VELOZ_SMARTLINK_SELECTORS = (
    '.smartlink a.button',
    '.smartlink .button[href]',
    'a[rel*="sponsored"]',       # Smartlinks have rel="sponsored nofollow noopener"
)


_VELOZ_DETECT_JS = """
() => {
  // Detection signals specific to Veloz theme
  return {
    isVeloz: document.querySelectorAll('.slot[data-slot]').length > 0
             || document.querySelectorAll('[data-slot]').length > 0
             || !!document.querySelector('.site-header .wrap.bar')
             || !!document.body.className.match(/\\bveloz\\b/i),
    slotCount: document.querySelectorAll('[data-slot]').length,
    slotIds: Array.from(document.querySelectorAll('[data-slot]'))
      .map(el => el.getAttribute('data-slot')).filter(Boolean),
    smartlinks: document.querySelectorAll('.smartlink a.button').length,
    cards: document.querySelectorAll('.card').length,
    anchorBar: !!document.querySelector('.slot-anchor'),
    hasProgress: !!document.querySelector('.progress'),
    templateCount: document.querySelectorAll('template[data-for]').length,
  };
}
"""


async def is_veloz_site(page: Any) -> bool:
    """Detect if the current page uses the Veloz theme."""
    try:
        result = await page.evaluate(_VELOZ_DETECT_JS)
        return bool(result.get("isVeloz"))
    except Exception:
        return False


async def get_veloz_summary(page: Any) -> dict:
    """Return Veloz-specific layout summary. Fields:
      isVeloz, slotCount, slotIds[], smartlinks, cards,
      anchorBar, hasProgress, templateCount
    """
    try:
        return await page.evaluate(_VELOZ_DETECT_JS)
    except Exception:
        return {"isVeloz": False}
