"""Detect whether the local Playwright Chromium has been patched by
rebrowser-patches. A patched build blunts the CDP `Runtime.enable` leak, the
`sourceURL` tell, and the Playwright-injected `__playwright__` globals."""
from __future__ import annotations

import os
from pathlib import Path


def _playwright_browsers_root() -> Path:
    override = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if override:
        return Path(override)
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ms-playwright"
    if os.uname().sysname == "Darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path.home() / ".cache" / "ms-playwright"


def patched_chromium_path() -> Path | None:
    root = _playwright_browsers_root()
    if not root.is_dir():
        return None
    candidates = sorted(root.glob("chromium-*"), reverse=True)
    return candidates[0] if candidates else None


def chromium_is_patched() -> bool:
    p = patched_chromium_path()
    return bool(p and (p / ".rebrowser-patched").exists())
