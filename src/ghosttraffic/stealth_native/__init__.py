"""Native-level stealth helpers: curl-impersonate wrapper + rebrowser-patches
detector. Everything degrades gracefully when the vendor tools are missing."""
from .http_client import ImpersonateClient, is_available as curl_impersonate_available
from .patches import chromium_is_patched, patched_chromium_path
from .cffi_client import (
    is_available as curl_cffi_available,
    get as cffi_get,
    post as cffi_post,
    pick_impersonate_profile,
)

__all__ = [
    "ImpersonateClient",
    "curl_impersonate_available",
    "chromium_is_patched",
    "patched_chromium_path",
    "curl_cffi_available",
    "cffi_get",
    "cffi_post",
    "pick_impersonate_profile",
]
