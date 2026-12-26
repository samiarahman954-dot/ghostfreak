"""v0.12.100 — passive ad-render monitor.

Chef complained ads still not showing + debug showed no reason why.
This module hooks every target session: records ad network requests,
responses, errors, and checks slot contents at the end. Then dumps
a summary to the debug sink so chef can SEE what happened.

Called from runner at end of target dwell. Writes 1 debug event
per outcome (rendered / empty / blocked / script_error / no_calls).
"""
from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

log = logging.getLogger(__name__)


# Known ad-network URL patterns (host contains any of these → ad call)
_AD_HOST_PATTERNS = (
    "adsterra", "bauval", "abscloud", "revenuecpmgate",
    "highperformanceformat", "topcreativeformat",
    "profitabledisplaynetwork", "displayverification",
    "monetag", "propellerads", "propu.sh", "onclkds",
    "quge5", "uplcm", "moutsamsamin", "disorderstatus",
    "kardmanav", "srvtrck", "paxoben", "geviphone", "clcktrck",
    "eluxer", "onclickperformance", "quasarturnedinboard",
    "hilltopads", "sprintservesrv", "admaven", "adcash",
    "doubleclick", "googlesyndication", "googleadservices",
    "media.net", "taboola", "outbrain", "revcontent",
)


def _is_ad_url(url: str) -> bool:
    """Strict matching so similar-named non-ad domains don't
    accidentally match. Pattern matches as a domain token:
    exact host equals the pattern, or host ends in '.<pattern>'."""
    if not url:
        return False
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not host:
        return False
    # Try full-domain pattern match first (e.g. "bauval.org" matches
    # bauval.org and cdn.bauval.org but NOT notbauval.org)
    for p in _AD_HOST_PATTERNS:
        if "." in p:
            if host == p or host.endswith("." + p):
                return True
        else:
            # Single-word pattern (e.g. "adsterra", "quge5") — must
            # be a domain LABEL in host, not substring. "adsterra"
            # matches adsterra.com, cdn.adsterra.io, but not
            # "fakeadsterratrick.com"
            labels = host.split(".")
            if p in labels:
                return True
    return False


class AdRenderMonitor:
    """Attach to a page; records ad-network traffic + verdict."""

    def __init__(self):
        self.ad_requests: list[dict] = []
        self.ad_responses: list[dict] = []
        self.ad_failures: list[dict] = []
        self.console_errors: list[str] = []

    def _wire_page(self, page: Any) -> None:
        """Internal: wire listeners to a single page object."""
        def on_request(req):
            try:
                if _is_ad_url(req.url):
                    self.ad_requests.append({
                        "url": req.url,
                        "method": req.method,
                        "resource_type": req.resource_type,
                    })
            except Exception:
                pass

        def on_response(resp):
            try:
                if _is_ad_url(resp.url):
                    self.ad_responses.append({
                        "url": resp.url,
                        "status": resp.status,
                    })
            except Exception:
                pass

        def on_request_failed(req):
            try:
                if _is_ad_url(req.url):
                    self.ad_failures.append({
                        "url": req.url,
                        "failure": req.failure or "unknown",
                    })
            except Exception:
                pass

        def on_console(msg):
            try:
                if msg.type == "error":
                    txt = msg.text
                    if any(p in txt.lower() for p in
                           ("ad", "advertis", "script", "src")):
                        self.console_errors.append(txt[:200])
            except Exception:
                pass

        try:
            page.on("request", on_request)
            page.on("response", on_response)
            page.on("requestfailed", on_request_failed)
            page.on("console", on_console)
        except Exception as e:
            log.debug("wire_page failed: %r", e)

    def attach(self, page: Any) -> None:
        """Wire listeners to the given page AND to any new page
        opened by its context (so popunders / `_blank` ad clicks
        also get tracked)."""
        self._wire_page(page)
        # Popunder tracking — Adsterra/Monetag popunders open new tabs
        # via `window.open()`. Hook context.on('page') so the monitor
        # follows them too.
        try:
            ctx = getattr(page, "context", None)
            if ctx is not None:
                def _on_new_page(newp):
                    try:
                        self._wire_page(newp)
                    except Exception:
                        pass
                ctx.on("page", _on_new_page)
        except Exception as e:
            log.debug("context popunder hook failed: %r", e)

    async def summarize_and_log(self, page: Any) -> dict:
        """Count ad containers on the page, measure how many are
        actually filled, and log the result to the debug sink."""
        try:
            summary = await page.evaluate(
                """
                () => {
                  const selectors = [
                    '[id*="ad-"]', '[id*="ads-"]',
                    '[class*="ad-"]', '[class*="ads-"]',
                    '[class*="banner"]', '[class*="sponsor"]',
                    'ins.adsbygoogle', 'div[id^="container-"]',
                    'div[data-cfasync]',
                    'iframe[src*="ads"]', 'iframe[src*="adsterra"]',
                    'iframe[src*="bauval"]', 'iframe[src*="abscloud"]',
                    'iframe[src*="doubleclick"]',
                  ];
                  const seen = new Set();
                  const containers = [];
                  for (const sel of selectors) {
                    try {
                      for (const el of document.querySelectorAll(sel)) {
                        if (seen.has(el)) continue;
                        seen.add(el);
                        const rect = el.getBoundingClientRect();
                        if (rect.width < 30 || rect.height < 30) continue;
                        // Check if slot is FILLED: has iframe or img
                        // child OR the element itself is iframe
                        const isIframe = el.tagName === 'IFRAME';
                        const hasFill = isIframe
                          || el.querySelector('iframe') != null
                          || el.querySelector('img') != null
                          || (el.textContent || '').trim().length > 20
                          || el.children.length > 0;
                        containers.push({
                          selector: sel,
                          w: Math.round(rect.width),
                          h: Math.round(rect.height),
                          filled: hasFill,
                        });
                      }
                    } catch (e) {}
                  }
                  return {
                    containers,
                    hasAds: document.querySelectorAll(
                      'iframe[src*="ads"],iframe[src*="bauval"],'
                      + 'iframe[src*="abscloud"],ins.adsbygoogle').length,
                  };
                }
                """
            )
        except Exception as e:
            log.debug("monitor summarize failed: %r", e)
            summary = {"containers": [], "hasAds": 0}

        containers = summary.get("containers", [])
        filled = sum(1 for c in containers if c.get("filled"))
        empty = len(containers) - filled

        result = {
            "ad_requests_fired": len(self.ad_requests),
            "ad_responses_ok": sum(
                1 for r in self.ad_responses if r["status"] == 200),
            "ad_responses_err": sum(
                1 for r in self.ad_responses if r["status"] >= 400),
            "ad_requests_failed": len(self.ad_failures),
            "containers_total": len(containers),
            "containers_filled": filled,
            "containers_empty": empty,
            "iframe_ads": summary.get("hasAds", 0),
            "console_errors": self.console_errors[:3],
        }

        # Dump to debug sink with a clear verdict
        verdict = "no_ad_calls"
        if len(self.ad_requests) > 0 and filled > 0:
            verdict = "rendered"
        elif len(self.ad_requests) > 0 and empty > 0:
            verdict = "requested_but_empty"
        elif len(self.ad_failures) > 0:
            verdict = "blocked_or_failed"
        elif empty > 0 and len(self.ad_requests) == 0:
            verdict = "no_ad_script_fired"

        result["verdict"] = verdict

        # Example error details for debugging
        if self.ad_failures:
            result["first_failure"] = self.ad_failures[0]
        if self.ad_responses:
            bad = [r for r in self.ad_responses if r["status"] >= 400]
            if bad:
                result["first_bad_status"] = bad[0]

        # Publish to debug sink
        try:
            from ghosttraffic.obs.debug import record
            level = "warning" if verdict in (
                "requested_but_empty", "blocked_or_failed",
                "no_ad_script_fired") else "info"
            record(
                source="ad.render",
                level=level,
                kind="verdict",
                message=f"ads verdict={verdict} fired={len(self.ad_requests)}"
                        f" filled={filled}/{len(containers)}",
                detail=result,
            )
        except Exception as e:
            log.debug("publish ad.render failed: %r", e)

        return result
