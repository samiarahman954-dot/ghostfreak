"""Ad-rendering diagnostic — v0.12.97.

Chef sees empty "Advertisement" grey box on monetized site when visiting
through our browser, but ads render fine in regular Chrome/Firefox.

This module opens a headed browser at a target URL, records EVERY
network request (especially ad network traffic), and reports what
ad scripts fired, what responses came back, and whether the ad
container has visible content.

Called from the API: POST /diag/ad-check  {"url": "https://..."}
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

log = logging.getLogger(__name__)


# Hosts we recognize as ad networks (expanded: see resource_blocker.AD_NETWORK_HOSTS)
AD_NETWORKS = {
    "adsterra", "highperformanceformat", "revenuecpmgate",
    "topcreativeformat", "profitabledisplaynetwork", "displayverification",
    "superauctions", "bebi", "pubna",
    "propellerads", "propu.sh", "onclickperformance", "onclkds",
    "hilltopads", "admaven", "adcash", "doubleclick", "googlesyndication",
    "googleadservices", "googletagmanager", "google-analytics",
    "media.net", "taboola", "outbrain",
}


def _is_ad(url: str) -> bool:
    return any(net in url.lower() for net in AD_NETWORKS)


async def ad_render_check(target_url: str, stealth_off: bool = False,
                           timeout_s: int = 25) -> dict[str, Any]:
    """Visit target_url in a headed Chromium, collect all ad-network
    requests/responses, check for visible ad content.

    Returns:
      {
        "url": target_url,
        "stealth": "on" | "off",
        "ad_requests":  [{url, method, status}, ...],
        "ad_blocked":   [{url, reason}, ...],  (requests that errored)
        "ad_containers": [{selector, has_content, size_px, visible}, ...],
        "console_errors": [...],
        "page_title": "...",
        "verdict": "ads_rendered" | "ads_requested_but_empty" | "ads_blocked" | "no_ad_calls",
      }
    """
    try:
        from patchright.async_api import async_playwright
    except Exception:
        try:
            from playwright.async_api import async_playwright
        except Exception as e:
            return {"error": f"playwright unavailable: {e!r}"}

    result: dict[str, Any] = {
        "url": target_url,
        "stealth": "off" if stealth_off else "on",
        "ad_requests": [],
        "ad_blocked": [],
        "ad_containers": [],
        "console_errors": [],
        "page_title": "",
        "verdict": "unknown",
    }

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900})

        # Stealth script is per-profile; we skip it in this diagnostic
        # for simplicity. stealth_off=True explicitly means "no stealth",
        # stealth_off=False means "would normally have stealth" (still
        # skipped here — the point of this tool is to isolate whether
        # the SITE sees our browser as a bot, not whether our stealth
        # works; a separate test harness covers stealth coverage).
        if stealth_off:
            log.debug("ad_diag: stealth explicitly disabled")

        page = await ctx.new_page()

        def _on_request(req):
            if _is_ad(req.url):
                result["ad_requests"].append({
                    "url": req.url[:200],
                    "method": req.method,
                    "resource_type": req.resource_type,
                })

        def _on_response(resp):
            if _is_ad(resp.url):
                for r in result["ad_requests"]:
                    if r.get("url") == resp.url[:200] and "status" not in r:
                        r["status"] = resp.status
                        break
                else:
                    result["ad_requests"].append({
                        "url": resp.url[:200],
                        "status": resp.status,
                    })

        def _on_requestfailed(req):
            if _is_ad(req.url):
                result["ad_blocked"].append({
                    "url": req.url[:200],
                    "reason": req.failure or "unknown",
                })

        def _on_console(msg):
            if msg.type == "error":
                result["console_errors"].append(str(msg.text)[:300])

        page.on("request", _on_request)
        page.on("response", _on_response)
        page.on("requestfailed", _on_requestfailed)
        page.on("console", _on_console)

        try:
            await page.goto(target_url, wait_until="networkidle",
                             timeout=timeout_s * 1000)
        except Exception as e:
            result["navigation_error"] = f"{e!r}"[:200]

        # Give ads 5 more seconds to render
        await asyncio.sleep(5)

        # Scroll to trigger lazy-loaded ads
        try:
            for frac in (0.3, 0.6, 0.9):
                await page.evaluate(
                    f"() => window.scrollTo({{top: document.body.scrollHeight * {frac}, behavior: 'instant'}})"
                )
                await asyncio.sleep(1.0)
        except Exception:
            pass

        try:
            result["page_title"] = await page.title()
        except Exception:
            pass

        # Find common ad containers + check visibility/content
        ad_selectors = [
            '[id*="ad-"]', '[id*="ads-"]', '[class*="ad-"]',
            '[class*="ads-"]', '[class*="banner"]',
            '[data-ad]', 'ins.adsbygoogle',
            'iframe[src*="ads"]', 'iframe[src*="adsterra"]',
            'iframe[src*="doubleclick"]',
        ]
        try:
            check_js = """
            (selectors) => {
              const out = [];
              for (const sel of selectors) {
                try {
                  const els = document.querySelectorAll(sel);
                  for (const el of els) {
                    const rect = el.getBoundingClientRect();
                    out.push({
                      selector: sel,
                      size_px: Math.round(rect.width) + 'x' + Math.round(rect.height),
                      visible: rect.width > 0 && rect.height > 0,
                      has_content: el.children.length > 0 || (el.innerText || '').length > 0,
                      has_iframe: !!el.querySelector('iframe'),
                      inner_html_len: (el.innerHTML || '').length,
                    });
                  }
                } catch (e) {}
              }
              return out;
            }
            """
            result["ad_containers"] = await page.evaluate(check_js, ad_selectors)
        except Exception:
            pass

        await ctx.close()
        await browser.close()

    # Verdict
    if not result["ad_requests"] and not result["ad_blocked"]:
        result["verdict"] = "no_ad_calls"
    elif result["ad_blocked"]:
        result["verdict"] = "ads_blocked"
    elif any(c.get("has_iframe") for c in result["ad_containers"]):
        result["verdict"] = "ads_rendered"
    elif any(c.get("inner_html_len", 0) > 200 for c in result["ad_containers"]):
        result["verdict"] = "ads_rendered"
    else:
        result["verdict"] = "ads_requested_but_empty"

    return result
