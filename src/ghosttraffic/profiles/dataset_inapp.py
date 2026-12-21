"""In-app browser UA patterns. When a profile's entry source is Facebook,
Instagram, or TikTok and the profile is mobile, swap in the app-specific UA
so the funnel matches what the ad network expects to see."""
from __future__ import annotations

from typing import Iterable


INAPP_PATTERNS: dict[str, list[str]] = {
    "facebook_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/450.0.0.42.112;FBBV/547892012;"
        "FBDV/iPhone15,3;FBMD/iPhone;FBSN/iOS;FBSV/17.4;FBSS/3;FBID/phone;FBLC/en_US]",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_7 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/14E304 [FBAN/FBIOS;FBAV/441.0.0.37.110;FBBV/532001001;"
        "FBDV/iPhone14,3;FBMD/iPhone;FBSN/iOS;FBSV/16.7;FBSS/3;FBID/phone;FBLC/en_US]",
    ],
    "facebook_android": [
        "Mozilla/5.0 (Linux; Android 14; SM-S918B Build/UP1A.231005.007; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/125.0.6422.112 "
        "Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/450.0.0.42.118;IABMV/1;]",
        "Mozilla/5.0 (Linux; Android 13; Pixel 7 Build/TQ3A.230805.001; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/122.0.6261.90 "
        "Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/447.0.0.52.84;IABMV/1;]",
    ],
    "instagram_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/15E148 Instagram 325.0.0.35.72 (iPhone15,3; "
        "iOS 17_4; en_US; en-US; scale=3.00; 1290x2796; 578041027)",
    ],
    "instagram_android": [
        "Mozilla/5.0 (Linux; Android 14; SM-S918B Build/UP1A.231005.007; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/125.0.6422.112 "
        "Mobile Safari/537.36 Instagram 324.0.0.35.73 Android "
        "(34/14; 450dpi; 1080x2268; samsung; SM-S918B; dm3q; qcom; en_US; 580031024)",
    ],
    "tiktok_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/15E148 musical_ly_33.1.0 JsSdk/2.0 "
        "NetType/WIFI Channel/App Store ByteLocale/en Region/US isDarkMode/0",
    ],
    "tiktok_android": [
        "Mozilla/5.0 (Linux; Android 13; SM-G990B Build/TP1A.220624.014; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/119.0.6045.193 "
        "Mobile Safari/537.36 trill_300503 JsSdk/1.0 NetType/WIFI "
        "Channel/googleplay AppName/musical_ly app_version/30.5.3 ByteLocale/en "
        "ByteFullLocale/en isDarkMode/0",
    ],
    "linkedin_ios": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/15E148 LinkedInApp 9.28.0",
    ],
}


def inapp_ua_for(source_id: str, device_os: str, rng) -> str | None:
    """Pick an in-app UA for a (source, OS) pair. Returns None if the source
    has no in-app flavor (e.g. google/reddit/direct — just use profile UA)."""
    key = _resolve_key(source_id, device_os)
    options = INAPP_PATTERNS.get(key)
    if not options:
        return None
    return rng.choice(options)


def _resolve_key(source_id: str, device_os: str) -> str:
    os_suffix = "ios" if device_os.lower() in {"ios", "iphone", "ipad"} else "android"
    if source_id == "facebook":
        return f"facebook_{os_suffix}"
    if source_id == "instagram":
        return f"instagram_{os_suffix}"
    if source_id == "tiktok":
        return f"tiktok_{os_suffix}"
    if source_id == "linkedin":
        return f"linkedin_{os_suffix}"
    return ""


def available_sources() -> Iterable[str]:
    return {"facebook", "instagram", "tiktok", "linkedin"}
