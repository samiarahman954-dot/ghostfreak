"""Native-level stealth helpers: curl-impersonate wrapper + rebrowser-patches
detector. Everything degrades gracefully when the vendor tools are missing."""
from .http_client import ImpersonateClient, is_available as curl_impersonate_available
from .patches import chromium_is_patched, patched_chromium_path

__all__ = [
    "ImpersonateClient",
    "curl_impersonate_available",
    "chromium_is_patched",
    "patched_chromium_path",
]
