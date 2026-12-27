from __future__ import annotations

import random
import uuid

from ghosttraffic.config import settings
from ghosttraffic.profiles.datasets.devices import (
    DESKTOP_DEVICES,
    MOBILE_DEVICES,
    DesktopDevice,
    MobileDevice,
)
from ghosttraffic.profiles.datasets.fonts import sample_fonts
from ghosttraffic.profiles.datasets.interests import (
    ACTIVE_HOURS_BY_CHRONO,
    CHRONOTYPES,
    INTEREST_POOL,
)
from ghosttraffic.profiles.datasets.locales import (
    LANGUAGE_STACKS,
    TIER1_CITIES,
    build_accept_language,
)
from ghosttraffic.profiles.datasets.user_agents import (
    CHROME_ANDROID_VERSIONS,
    CHROME_VERSIONS,
    EDGE_VERSIONS,
    FIREFOX_VERSIONS,
    SAFARI_IOS_VERSIONS,
    SAFARI_MAC_VERSIONS,
    SAMSUNG_VERSIONS,
    build_chrome_android_ua,
    build_chrome_desktop_ua,
    build_edge_desktop_ua,
    build_firefox_desktop_ua,
    build_safari_ios_ua,
    build_safari_mac_ua,
    build_samsung_internet_ua,
)
from ghosttraffic.profiles.schema import ProfileBlueprint


# v0.12.108 — joint-distribution guard. Rejects fingerprints whose
# (os × browser × gpu × fonts × timezone × device_type) combination
# would read as impossible to FingerprintJS Pro / ClientJS / cross-site
# visitor DBs. Caught at generation; impossible profiles are discarded
# and regenerated (up to _MAX_REGEN_TRIES per profile).
_MAX_REGEN_TRIES = 8


# v0.12.109 — device-model → specs lookup table. Finer joint-dist
# check: a known device model must match the RAM / screen / DPR /
# touch_points it actually ships with. Fingerprint DBs cross-ref
# (model, ram_gb) and (model, screen_wxh) — mismatches are instant
# synthetic-traffic signals.
#
# Table is intentionally sparse (top-20 phones by Adsterra traffic
# share + major iPads + top MacBooks); unknown models skip the check.
# Expand over time from gsmarena.com / apple spec pages.
_DEVICE_SPECS: dict[str, dict] = {
    # iPhone (model → (ram_gb, screen_w, screen_h, dpr, touch_points))
    "iPhone 15 Pro Max":  {"ram": 8, "w": 430, "h": 932, "dpr": 3, "tp": 5},
    "iPhone 15 Pro":      {"ram": 8, "w": 393, "h": 852, "dpr": 3, "tp": 5},
    "iPhone 15 Plus":     {"ram": 6, "w": 430, "h": 932, "dpr": 3, "tp": 5},
    "iPhone 15":          {"ram": 6, "w": 393, "h": 852, "dpr": 3, "tp": 5},
    "iPhone 14 Pro Max":  {"ram": 6, "w": 430, "h": 932, "dpr": 3, "tp": 5},
    "iPhone 14 Pro":      {"ram": 6, "w": 393, "h": 852, "dpr": 3, "tp": 5},
    "iPhone 14 Plus":     {"ram": 6, "w": 428, "h": 926, "dpr": 3, "tp": 5},
    "iPhone 14":          {"ram": 6, "w": 390, "h": 844, "dpr": 3, "tp": 5},
    "iPhone 13":          {"ram": 4, "w": 390, "h": 844, "dpr": 3, "tp": 5},
    "iPhone 13 mini":     {"ram": 4, "w": 375, "h": 812, "dpr": 3, "tp": 5},
    "iPhone 12":          {"ram": 4, "w": 390, "h": 844, "dpr": 3, "tp": 5},
    "iPhone SE (3rd)":    {"ram": 4, "w": 375, "h": 667, "dpr": 2, "tp": 5},
    # iPad
    "iPad Pro 12.9":      {"ram": 8, "w": 1024, "h": 1366, "dpr": 2, "tp": 11},
    "iPad Air":           {"ram": 8, "w": 820, "h": 1180, "dpr": 2, "tp": 11},
    "iPad":               {"ram": 4, "w": 810, "h": 1080, "dpr": 2, "tp": 10},
    # MacBook (dpr 2 on retina)
    "MacBook Pro 14":     {"ram": 16, "w": 1512, "h": 982, "dpr": 2, "tp": 0},
    "MacBook Pro 16":     {"ram": 16, "w": 1728, "h": 1117, "dpr": 2, "tp": 0},
    "MacBook Air 13":     {"ram": 8,  "w": 1440, "h": 900, "dpr": 2, "tp": 0},
    # Samsung Galaxy (top sellers)
    "Galaxy S24 Ultra":   {"ram": 12, "w": 412, "h": 915, "dpr": 3.5, "tp": 10},
    "Galaxy S24":         {"ram": 8,  "w": 360, "h": 780, "dpr": 3.0, "tp": 10},
    "Galaxy S23 Ultra":   {"ram": 12, "w": 412, "h": 915, "dpr": 3.5, "tp": 10},
    "Galaxy S23":         {"ram": 8,  "w": 360, "h": 780, "dpr": 3.0, "tp": 10},
    "Galaxy A54":         {"ram": 8,  "w": 360, "h": 780, "dpr": 3.0, "tp": 10},
    # Pixel
    "Pixel 8 Pro":        {"ram": 12, "w": 412, "h": 892, "dpr": 3.0, "tp": 10},
    "Pixel 8":            {"ram": 8,  "w": 412, "h": 892, "dpr": 2.625, "tp": 10},
    "Pixel 7":            {"ram": 8,  "w": 412, "h": 915, "dpr": 2.625, "tp": 10},
}


def _device_spec_violation(bp) -> str | None:
    """Return a reason string if bp violates its known device spec,
    else None. Unknown models skip (returns None)."""
    model = (bp.device_model or "").strip()
    spec = _DEVICE_SPECS.get(model)
    if not spec:
        return None
    # Allow small screen variance (orientation swap, soft nav bar).
    def _close(a, b, tol=0.05):
        try:
            return abs(float(a) - float(b)) <= max(1.0, float(b) * tol)
        except (TypeError, ValueError):
            return False
    if bp.device_memory_gb and spec["ram"] and bp.device_memory_gb != spec["ram"]:
        return f"{model}: ram_gb={bp.device_memory_gb} ships {spec['ram']}"
    # Portrait OR landscape (w×h or h×w) both acceptable.
    w, h = bp.screen_width, bp.screen_height
    if not (
        (_close(w, spec["w"]) and _close(h, spec["h"])) or
        (_close(w, spec["h"]) and _close(h, spec["w"]))
    ):
        return (f"{model}: screen={w}x{h} ships {spec['w']}x{spec['h']}")
    if not _close(bp.device_pixel_ratio, spec["dpr"], tol=0.1):
        return (f"{model}: dpr={bp.device_pixel_ratio} ships {spec['dpr']}")
    return None


def _is_impossible_profile(bp) -> tuple[bool, str]:
    """Return (impossible, reason). Reason is only set if impossible."""
    os_fam = str(getattr(bp.os_family, "value", bp.os_family)).lower()
    browser = str(getattr(bp.browser, "value", bp.browser)).lower()
    gpu = (bp.gpu_vendor or "").lower() + " " + (bp.gpu_renderer or "").lower()
    device = str(getattr(bp.device_type, "value", bp.device_type)).lower()
    ua = (bp.user_agent or "")
    tz = bp.timezone or ""

    # iOS Safari must have Apple GPU strings
    if os_fam == "ios" and "apple" not in gpu and "powervr" not in gpu:
        return True, f"ios without Apple/PowerVR GPU: {gpu!r}"
    # Mac Safari must have Apple GPU
    if os_fam == "macos" and browser == "safari" and "apple" not in gpu and "amd" not in gpu and "intel" not in gpu:
        return True, f"macOS Safari with non-Apple/AMD/Intel GPU: {gpu!r}"
    # Android device with Intel/AMD/NVIDIA desktop GPU = impossible
    if os_fam == "android" and any(x in gpu for x in ("nvidia", "radeon", "intel(r)")):
        return True, f"android with desktop GPU: {gpu!r}"
    # Windows UA with Apple GPU = impossible
    if os_fam == "windows" and "apple" in gpu:
        return True, f"windows with Apple GPU: {gpu!r}"
    # Mobile device_type must have touch_points > 0
    if device == "mobile" and (bp.touch_points or 0) < 1:
        return True, "mobile device with touch_points=0"
    # Desktop device must have touch_points == 0 (ignore convertibles)
    if device == "desktop" and (bp.touch_points or 0) > 0:
        return True, f"desktop with touch_points={bp.touch_points}"
    # Safari UA with Chrome in UA string or vice-versa
    if browser == "safari" and "Chrome/" in ua and "CriOS" not in ua:
        return True, "Safari browser tag but Chrome/ in UA"
    if browser == "chrome" and "Safari/" in ua and "Chrome/" not in ua:
        return True, "Chrome browser tag but Safari-only UA"
    # Timezone / country gross mismatch (not exhaustive but catches the obvious)
    _TZ_COUNTRY_HINT = {
        "America/": {"US", "CA", "MX", "BR", "AR", "CL", "CO", "PE"},
        "Europe/":  {"GB", "DE", "FR", "ES", "IT", "NL", "PL", "SE", "NO", "FI", "DK", "CH", "AT", "BE", "IE", "PT", "CZ", "HU", "RO", "GR", "RU"},
        "Asia/":    {"IN", "JP", "KR", "CN", "SG", "HK", "TW", "TH", "VN", "MY", "ID", "PH", "AE", "SA", "IL", "TR", "RU"},
        "Africa/":  {"ZA", "NG", "EG", "KE", "MA"},
        "Australia/": {"AU", "NZ"},
        "Pacific/": {"AU", "NZ", "US"},
    }
    for prefix, oks in _TZ_COUNTRY_HINT.items():
        if tz.startswith(prefix) and bp.geo_country and bp.geo_country not in oks:
            return True, f"tz={tz} inconsistent with country={bp.geo_country}"
    # v0.12.109 — device-spec cross-check
    reason = _device_spec_violation(bp)
    if reason:
        return True, reason
    return False, ""


class ProfileGenerator:
    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)
        self._cfg = settings.generator
        self._rejected = 0

    def generate_many(self, count: int | None = None) -> list[ProfileBlueprint]:
        n = count or self._cfg.total_profiles
        out: list[ProfileBlueprint] = []
        while len(out) < n:
            bp = self.generate_one()
            # Validate the full joint distribution; regenerate on impossible.
            impossible, reason = _is_impossible_profile(bp)
            if impossible:
                self._rejected += 1
                # Hard safety stop: if we've rejected 3× what we want,
                # something in the pool weights is misconfigured —
                # surface a log but keep shipping what we have.
                if self._rejected > n * 3:
                    import logging as _l
                    _l.getLogger(__name__).warning(
                        "profile_generator: rejected %d profiles for "
                        "impossible joint dist (last reason: %s). "
                        "Shipping %d/%d.",
                        self._rejected, reason, len(out), n,
                    )
                    break
                continue
            out.append(bp)
        return out

    def generate_one(self) -> ProfileBlueprint:
        device_type = self._pick_weighted({
            "mobile": self._cfg.mobile_share,
            "desktop": self._cfg.desktop_share,
            "tablet": self._cfg.tablet_share,
        })
        if device_type == "mobile":
            return self._build_mobile()
        return self._build_desktop()

    def _build_mobile(self) -> ProfileBlueprint:
        family = self._pick_weighted(self._cfg.mobile_browsers)
        if family == "safari_ios":
            device = self._pick([d for d in MOBILE_DEVICES if d.os_family == "ios"])
        elif family == "samsung_internet":
            samsung = [d for d in MOBILE_DEVICES if d.manufacturer == "Samsung"]
            device = self._pick(samsung) if samsung else self._pick(MOBILE_DEVICES)
        else:
            device = self._pick([d for d in MOBILE_DEVICES if d.os_family == "android"])
        os_version = self._pick(device.os_versions)

        if family == "safari_ios":
            safari_ver, webkit_ver = self._pick(SAFARI_IOS_VERSIONS)
            ua = build_safari_ios_ua(os_version, safari_ver, webkit_ver)
            browser, browser_ver = "safari_ios", safari_ver
        elif family == "samsung_internet":
            samsung_ver = self._pick(SAMSUNG_VERSIONS)
            chrome_ver = self._pick(CHROME_ANDROID_VERSIONS)
            ua = build_samsung_internet_ua(os_version, device.code, samsung_ver, chrome_ver)
            browser, browser_ver = "samsung", samsung_ver
        else:
            chrome_ver = self._pick(CHROME_ANDROID_VERSIONS)
            ua = build_chrome_android_ua(os_version, device.code, chrome_ver)
            browser, browser_ver = "chrome_android", chrome_ver

        return self._assemble(device, "mobile", os_version, browser, browser_ver, ua)

    def _build_desktop(self) -> ProfileBlueprint:
        family = self._pick_weighted(self._cfg.desktop_browsers)
        if family == "safari":
            device = self._pick([d for d in DESKTOP_DEVICES if d.os_family == "macos"])
        else:
            device = self._pick(DESKTOP_DEVICES)
        os_version = self._pick(device.os_versions)

        if family == "chrome":
            chrome_ver = self._pick(CHROME_VERSIONS)
            ua = build_chrome_desktop_ua(device.os_family, os_version, chrome_ver)
            browser, browser_ver = "chrome", chrome_ver
        elif family == "edge":
            edge_ver = self._pick(EDGE_VERSIONS)
            chrome_ver = self._pick(CHROME_VERSIONS)
            ua = build_edge_desktop_ua(device.os_family, os_version, edge_ver, chrome_ver)
            browser, browser_ver = "edge", edge_ver
        elif family == "firefox":
            ff_ver = self._pick(FIREFOX_VERSIONS)
            ua = build_firefox_desktop_ua(device.os_family, os_version, ff_ver)
            browser, browser_ver = "firefox", ff_ver
        else:
            safari_ver, webkit_ver = self._pick(SAFARI_MAC_VERSIONS)
            ua = build_safari_mac_ua(os_version, safari_ver, webkit_ver)
            browser, browser_ver = "safari", safari_ver

        return self._assemble(device, "desktop", os_version, browser, browser_ver, ua)

    def _assemble(self, device_obj, device_type, os_version,
                  browser, browser_ver, user_agent) -> ProfileBlueprint:
        country = self._pick_weighted(self._cfg.geo_distribution)
        country_cities = [c for c in TIER1_CITIES if c.country == country]
        city = self._pick(country_cities) if country_cities else self._pick(TIER1_CITIES)

        lat = city.lat + self._rng.uniform(-0.12, 0.12)
        lng = city.lng + self._rng.uniform(-0.12, 0.12)

        lang_options = LANGUAGE_STACKS.get(city.country, [["en-US", "en"]])
        languages = self._pick(lang_options)
        accept_lang = build_accept_language(languages)
        expected_isp = self._pick(city.isps)

        chronotype = self._pick(CHRONOTYPES)
        active_hours = ACTIVE_HOURS_BY_CHRONO[chronotype]

        interests = self._rng.sample(list(INTEREST_POOL.keys()),
                                      k=self._rng.randint(1, 3))
        keywords: list[str] = []
        for topic in interests:
            keywords.extend(
                self._rng.sample(INTEREST_POOL[topic],
                                 k=min(len(INTEREST_POOL[topic]),
                                       self._rng.randint(8, 15)))
            )
        self._rng.shuffle(keywords)

        # v0.12.86: removed tier-1 bot-detection sites from the pool.
        # etsy, amazon, ebay, pinterest, quora, reddit, linkedin, imdb
        # use Akamai Bot Manager / own enterprise detection — they
        # block our warmup visits and waste the proxy IP. Replaced
        # with low-detection news/content sites.
        site_pool = [
            "wikipedia.org", "en.wikipedia.org", "bbc.com",
            "theguardian.com", "cnn.com", "nytimes.com",
            "weather.com", "medium.com", "github.com",
            "news.ycombinator.com", "stackoverflow.com",
            "youtube.com",  # Google-owned; tolerates residential well
            "duckduckgo.com", "wired.com", "arstechnica.com",
            "techcrunch.com", "theverge.com", "engadget.com",
        ]
        preferred_sites = self._rng.sample(site_pool, k=self._rng.randint(6, 12))

        b = settings.behavior
        reading_wpm = self._rng.randint(*b.reading_wpm_range)
        typing_wpm = self._rng.randint(*b.typing_wpm_range)
        mouse_lo, mouse_hi = b.mouse_speed_px_sec_range
        mouse_mu = self._rng.uniform(mouse_lo, mouse_hi)
        mouse_sigma = mouse_mu * self._rng.uniform(0.15, 0.30)
        click_sig_lo, click_sig_hi = b.click_precision_sigma_range
        click_sigma = self._rng.uniform(click_sig_lo, click_sig_hi)
        scroll_velocity = self._rng.uniform(400, 1200)

        fonts = sample_fonts(self._rng, device_obj.os_family)

        canvas_seed = self._rng.getrandbits(31)
        webgl_seed = self._rng.getrandbits(31)
        audio_seed = self._rng.getrandbits(31)
        rects_seed = self._rng.getrandbits(31)

        weekend_active = self._rng.random() > 0.15
        label = self._mint_label(device_obj, browser, country)

        return ProfileBlueprint(
            label=label,
            device_type=device_type,
            os_family=device_obj.os_family,
            os_version=os_version,
            manufacturer=device_obj.manufacturer,
            device_model=getattr(device_obj, "model", device_obj.manufacturer),
            browser=browser,
            browser_version=browser_ver,
            user_agent=user_agent,
            screen_width=device_obj.screen_w,
            screen_height=device_obj.screen_h,
            device_pixel_ratio=device_obj.dpr,
            color_depth=24,
            touch_points=getattr(device_obj, "touch_points", 0),
            cpu_cores=device_obj.cpu_cores,
            device_memory_gb=device_obj.ram_gb,
            gpu_vendor=device_obj.gpu_vendor,
            gpu_renderer=device_obj.gpu_renderer,
            timezone=city.tz,
            languages=languages,
            accept_language=accept_lang,
            geo_country=city.country,
            geo_city=city.city,
            geo_lat=round(lat, 6),
            geo_lng=round(lng, 6),
            expected_isp=expected_isp,
            canvas_seed=canvas_seed,
            webgl_seed=webgl_seed,
            audio_seed=audio_seed,
            client_rects_seed=rects_seed,
            mouse_speed_mu=round(mouse_mu, 3),
            mouse_speed_sigma=round(mouse_sigma, 3),
            click_precision_sigma=round(click_sigma, 3),
            scroll_velocity_mu=round(scroll_velocity, 3),
            reading_wpm=reading_wpm,
            typing_wpm=typing_wpm,
            active_hours=active_hours,
            weekend_active=weekend_active,
            chronotype=chronotype,
            interests=interests,
            search_keywords=keywords[:180],
            preferred_sites=preferred_sites,
            fonts=fonts,
        )

    def _pick(self, pool):
        return self._rng.choice(list(pool))

    def _pick_weighted(self, weights: dict[str, float]) -> str:
        items = [(k, v) for k, v in weights.items() if v > 0]
        total = sum(v for _, v in items)
        r = self._rng.random() * total
        acc = 0.0
        for k, v in items:
            acc += v
            if r <= acc:
                return k
        return items[-1][0]

    def _mint_label(self, device, browser: str, country: str) -> str:
        short = uuid.uuid4().hex[:6]
        tag = "m" if hasattr(device, "touch_points") and device.touch_points else "d"
        return f"{country.lower()}_{tag}_{browser[:6]}_{short}"
