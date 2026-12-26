"""Challenge solver — v0.12.87 Defeat Pack.

When a session hits an Akamai sensor_data / Cloudflare Turnstile /
DataDome JS challenge, two paths:

  1. ROTATE: discard the IP, acquire new one (cheap, low success)
  2. SOLVE: outsource the challenge to CapSolver/2captcha
     ($0.5-$3 per solve, ~90% success)

This module provides the abstraction. Providers are pluggable via
env credentials — no provider configured = no solve attempted,
just rotate.

Chef sets: GT_CAPSOLVER_API_KEY or GT_2CAPTCHA_API_KEY to enable.
"""
from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class SolveResult:
    ok: bool
    token: str | None = None
    provider: str | None = None
    cost_usd: float = 0.0
    error: str | None = None


class ChallengeSolver:
    """Dispatches challenges to the first configured provider."""

    def __init__(self) -> None:
        self.capsolver_key = os.environ.get("GT_CAPSOLVER_API_KEY", "").strip()
        self.twocaptcha_key = os.environ.get("GT_2CAPTCHA_API_KEY", "").strip()

    def has_any_provider(self) -> bool:
        return bool(self.capsolver_key or self.twocaptcha_key)

    async def solve_turnstile(self, site_key: str, url: str) -> SolveResult:
        if self.capsolver_key:
            return await self._capsolver_turnstile(site_key, url)
        if self.twocaptcha_key:
            return await self._twocaptcha_turnstile(site_key, url)
        return SolveResult(ok=False, error="no solver provider configured")

    async def solve_hcaptcha(self, site_key: str, url: str) -> SolveResult:
        if self.capsolver_key:
            return await self._capsolver_hcaptcha(site_key, url)
        if self.twocaptcha_key:
            return await self._twocaptcha_hcaptcha(site_key, url)
        return SolveResult(ok=False, error="no solver provider configured")

    async def solve_akamai_sensor_data(self, url: str,
                                        user_agent: str) -> SolveResult:
        """Akamai BMP sensor_data — only CapSolver supports this today."""
        if self.capsolver_key:
            return await self._capsolver_akamai(url, user_agent)
        return SolveResult(ok=False,
                           error="Akamai sensor_data requires CapSolver "
                                 "(2captcha doesn't support)")

    async def _capsolver_turnstile(self, site_key: str, url: str) -> SolveResult:
        return await self._capsolver_generic({
            "type": "AntiTurnstileTaskProxyLess",
            "websiteURL": url,
            "websiteKey": site_key,
        })

    async def _capsolver_hcaptcha(self, site_key: str, url: str) -> SolveResult:
        return await self._capsolver_generic({
            "type": "HCaptchaTaskProxyLess",
            "websiteURL": url,
            "websiteKey": site_key,
        })

    async def _capsolver_akamai(self, url: str, user_agent: str) -> SolveResult:
        return await self._capsolver_generic({
            "type": "AntiAkamaiBMPTask",
            "packageName": "de.zalando.mobile",
            "country": "US",
        })

    async def _capsolver_generic(self, task: dict) -> SolveResult:
        import httpx
        try:
            payload = {"clientKey": self.capsolver_key, "task": task}
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post("https://api.capsolver.com/createTask",
                                       json=payload)
                r.raise_for_status()
                data = r.json()
                if data.get("errorId") != 0:
                    return SolveResult(ok=False, provider="capsolver",
                                       error=data.get("errorDescription", "?"))
                task_id = data.get("taskId")
                # Poll up to 60 seconds
                for _ in range(60):
                    await asyncio.sleep(1)
                    r = await client.post(
                        "https://api.capsolver.com/getTaskResult",
                        json={"clientKey": self.capsolver_key,
                              "taskId": task_id},
                    )
                    r.raise_for_status()
                    data = r.json()
                    if data.get("status") == "ready":
                        sol = data.get("solution", {})
                        token = (sol.get("token") or sol.get("gRecaptchaResponse")
                                 or sol.get("sensorData") or "")
                        return SolveResult(ok=True, token=token,
                                           provider="capsolver",
                                           cost_usd=0.001)
                    if data.get("errorId"):
                        return SolveResult(ok=False, provider="capsolver",
                                           error=data.get("errorDescription",
                                                          "poll error"))
            return SolveResult(ok=False, provider="capsolver",
                               error="solve timeout 60s")
        except Exception as e:
            return SolveResult(ok=False, provider="capsolver", error=repr(e))

    async def _twocaptcha_turnstile(self, site_key: str, url: str) -> SolveResult:
        return await self._twocaptcha_generic({
            "method": "turnstile",
            "sitekey": site_key,
            "pageurl": url,
        })

    async def _twocaptcha_hcaptcha(self, site_key: str, url: str) -> SolveResult:
        return await self._twocaptcha_generic({
            "method": "hcaptcha",
            "sitekey": site_key,
            "pageurl": url,
        })

    async def _twocaptcha_generic(self, params: dict) -> SolveResult:
        import httpx
        try:
            base = {"key": self.twocaptcha_key, "json": 1}
            base.update(params)
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post("https://2captcha.com/in.php", data=base)
                r.raise_for_status()
                data = r.json()
                if data.get("status") != 1:
                    return SolveResult(ok=False, provider="2captcha",
                                       error=data.get("request", "?"))
                captcha_id = data.get("request")
                # Poll up to 60 seconds
                for _ in range(60):
                    await asyncio.sleep(2)
                    r = await client.get("https://2captcha.com/res.php",
                                          params={
                                              "key": self.twocaptcha_key,
                                              "action": "get",
                                              "id": captcha_id,
                                              "json": 1,
                                          })
                    r.raise_for_status()
                    data = r.json()
                    if data.get("status") == 1:
                        return SolveResult(ok=True,
                                           token=data.get("request"),
                                           provider="2captcha",
                                           cost_usd=0.003)
                    req = str(data.get("request", ""))
                    if req not in ("CAPCHA_NOT_READY",):
                        return SolveResult(ok=False, provider="2captcha",
                                           error=req)
            return SolveResult(ok=False, provider="2captcha",
                               error="solve timeout 120s")
        except Exception as e:
            return SolveResult(ok=False, provider="2captcha", error=repr(e))


_global: ChallengeSolver | None = None


def get_solver() -> ChallengeSolver:
    global _global
    if _global is None:
        _global = ChallengeSolver()
    return _global
