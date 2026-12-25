"""CreepJS trust-score runner. Lives in the main package so both the CLI and
the integration test can call it without pulling tests/ onto the Python path."""
from __future__ import annotations

import re
import time
from typing import Any


def score_profiles(count: int = 3, headed: bool = False) -> list[dict[str, Any]]:
    """Launch N sessions against creepjs and extract the trust score.

    Score range: 0-100. Healthy stealth stacks typically land 60-80. Below 45
    means something obvious is leaking (webdriver flag, headless UA, CDP tell,
    mismatched UA vs. chromium build)."""
    from patchright.sync_api import sync_playwright

    from ghosttraffic.browser.fingerprint import derive
    from ghosttraffic.browser.launcher import context_options, launch_options
    from ghosttraffic.browser.stealth import build_init_script
    from ghosttraffic.profiles.generator import ProfileGenerator

    gen = ProfileGenerator(seed=int(time.time()))
    bps = gen.generate_many(count)
    out: list[dict[str, Any]] = []

    with sync_playwright() as p:
        for bp in bps:
            opts = launch_options(bp)
            if headed:
                opts["headless"] = False
            browser = p.chromium.launch(**opts)
            try:
                ctx = browser.new_context(**context_options(bp, lease=None))
                # stealth.build_init_script takes a Profile-shaped object +
                # a Fingerprint — BlueprintProfile satisfies the duck-typed
                # attribute set that both functions read.
                fp = derive(bp)
                ctx.add_init_script(build_init_script(bp, fp))
                page = ctx.new_page()
                page.goto("https://abrahamjuliot.github.io/creepjs/",
                          wait_until="networkidle", timeout=60_000)
                page.wait_for_selector("#fingerprint-data", timeout=30_000)
                page.wait_for_timeout(3_000)
                text = page.text_content("#fingerprint-data") or ""
                out.append({
                    "profile": bp.label,
                    "score": _extract_score(text),
                    "notes": _extract_notes(text),
                })
                ctx.close()
            finally:
                browser.close()
    return out


def _extract_score(text: str) -> int:
    m = re.search(r"trust\s*score[^\d]*(\d{1,3})", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(\d{1,3})\s*%", text)
    return int(m.group(1)) if m else 0


def _extract_notes(text: str) -> str:
    hits = re.findall(r"(lies\s*detected[:\s]*\d+|bot\s*patterns[:\s]*\d+)",
                      text, re.IGNORECASE)
    return " | ".join(hits) if hits else ""
