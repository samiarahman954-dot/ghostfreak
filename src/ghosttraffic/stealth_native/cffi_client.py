"""curl_cffi wrapper — Python-native Chrome TLS impersonation (JA3/JA4).

curl_cffi is a Python binding to curl-impersonate. Unlike the subprocess
wrapper in http_client.py (which needs a compiled binary on disk),
curl_cffi is a pure pip install and works on Windows out of the box,
which is critical for chef's Windows installer.

Use this for any non-browser HTTP request where the destination could
profile the TLS fingerprint:
  - Proxy canary checks (ipinfo.io, ifconfig.co)
  - Pre-session cookie bank seeding
  - Referrer-chain pre-hops
"""
from __future__ import annotations

import logging
import random
from typing import Any

log = logging.getLogger(__name__)


def is_available() -> bool:
    try:
        import curl_cffi  # noqa: F401
        return True
    except Exception:
        return False


# Chrome versions curl_cffi can impersonate — rotate to avoid pattern.
CHROME_IMPERSONATE_PROFILES = (
    "chrome120", "chrome123", "chrome124", "chrome131",
)

SAFARI_IMPERSONATE_PROFILES = (
    "safari17_0", "safari18_0",
)


def pick_impersonate_profile(browser_family: str | None = None,
                             rng: random.Random | None = None) -> str:
    """Pick a curl_cffi impersonation profile. If browser_family hints
    'safari' we pick a Safari TLS profile; otherwise Chrome (default).

    Random rotation avoids the proxy seeing the same JA3 from every
    canary check — which would itself be a pattern tell.
    """
    rng = rng or random.Random()
    family = (browser_family or "").lower()
    if "safari" in family:
        return rng.choice(SAFARI_IMPERSONATE_PROFILES)
    return rng.choice(CHROME_IMPERSONATE_PROFILES)


def get(url: str, *, proxy: str | None = None,
        timeout: float = 15.0,
        headers: dict[str, str] | None = None,
        impersonate: str | None = None,
        browser_family: str | None = None) -> Any:
    """GET a URL with Chrome TLS impersonation. Raises on HTTP error.

    Returns a curl_cffi Response object (has .status_code, .json(),
    .text, .content, .headers).
    """
    import curl_cffi.requests as cr
    if impersonate is None:
        impersonate = pick_impersonate_profile(browser_family)
    kw: dict[str, Any] = {
        "impersonate": impersonate,
        "timeout": timeout,
    }
    if proxy:
        kw["proxies"] = {"http": proxy, "https": proxy}
    if headers:
        kw["headers"] = headers
    return cr.get(url, **kw)


def post(url: str, *, data: Any = None, json: Any = None,
         proxy: str | None = None,
         timeout: float = 15.0,
         headers: dict[str, str] | None = None,
         impersonate: str | None = None,
         browser_family: str | None = None) -> Any:
    import curl_cffi.requests as cr
    if impersonate is None:
        impersonate = pick_impersonate_profile(browser_family)
    kw: dict[str, Any] = {
        "impersonate": impersonate,
        "timeout": timeout,
    }
    if proxy:
        kw["proxies"] = {"http": proxy, "https": proxy}
    if headers:
        kw["headers"] = headers
    if json is not None:
        kw["json"] = json
    if data is not None:
        kw["data"] = data
    return cr.post(url, **kw)
