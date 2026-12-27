from __future__ import annotations

import os
from typing import Any

from ghosttraffic.browser.stealth import client_hints_headers
from ghosttraffic.db.models import Profile
from ghosttraffic.proxies.models import ProxyLease
from ghosttraffic.stealth_native import chromium_is_patched, patched_chromium_path


# v0.12.106.1 — HOTFIX for Adsterra bot grading / empty ad slots.
#
# ROOT CAUSE (why ads were not rendering on v0.12.106 and earlier):
#
# Chromium's command-line parser (base::CommandLine) stores switches in a
# map keyed by switch name. A SECOND `--disable-features=X,Y` on the same
# command line OVERWRITES the first — only the LAST occurrence survives.
# Playwright/patchright pass our args list verbatim, so the exact same
# overwrite happens.
#
# v0.12.106 launcher passed FIVE separate `--disable-features=...` flags.
# Only the last one actually took effect. Every earlier disable was
# SILENTLY DROPPED, including:
#
#   - AutomationControlled      → navigator.webdriver tells still visible
#   - IsolateOrigins,site-per-process → site isolation on → cross-origin
#                                       ad iframes blocked from parent context
#   - DnsOverHttps              → Chrome's DoH bypassed the proxy → real IP
#                                 leaked into the DNS lookup every Adsterra
#                                 impression triggers → mismatch = bot score
#   - WebRtcHideLocalIpsWithMdns → WebRTC mDNS candidates exposed the real
#                                  local IP → classic bot tell Adsterra grades on
#   - UseDnsHttpsSvcb, ParallelDownloading
#   - AsyncDns, NetworkPrediction → DNS prefetch leaks via local resolver
#   - EnableIPv6ReachabilityCheck → IPv6 Happy-Eyeballs race hit Adsterra on
#                                   the real dual-stack IP (SmartProxy is IPv4-only)
#
# Only the LAST block — MediaRouter + DialMediaRouteProvider +
# SignedHTTPExchange + InterestFeedContentSuggestions — was ever applied.
# Result: Adsterra saw proxy IP vs. real-IP DNS mismatch + WebRTC leak +
# webdriver signal, graded every impression as non-human, returned no-fill.
# Chef saw the grey "Advertisement" placeholder because the ad slot's
# container rendered but the DSP returned zero creative.
#
# FIX: consolidate every `--disable-features=` into ONE entry per flag list,
# so no overwrite can occur. The joined set is constructed from readable
# per-group tuples so comments stay next to their features.
#
# Enforced by tests/test_v106_hotfix_feature_merge.py — launch_args() output
# must contain at most ONE `--disable-features=` and at most ONE
# `--enable-features=` flag.


# ---- Disabled features (BASE) ------------------------------------------------
# Every tuple below is a logically-grouped reason bundle; they're joined
# into a single `--disable-features=` command-line entry at module load.

# Automation / site-isolation tells. AutomationControlled is also disabled
# at the blink layer via `--disable-blink-features=AutomationControlled`;
# the features-layer disable below is what kills the fingerprintable JS
# surface that site isolation + automation hook adds.
_DF_AUTOMATION = ("IsolateOrigins", "site-per-process", "AutomationControlled")

# Network-layer proxy leak plugs (v0.12.53). Each one has its own way of
# bypassing the per-session proxy and exposing chef's real IP to Adsterra:
#   - WebRtcHideLocalIpsWithMdns → removes .local mDNS candidate shape that
#     some anti-bot graders flag; absence matches a real corp-network user.
#   - DnsOverHttps / UseDnsHttpsSvcb → stops Chrome's built-in DoH from
#     routing DNS around the HTTP CONNECT proxy; DNS now rides the same
#     path as the request, so the DNS server only ever sees the proxy IP.
#   - NetworkTimeServiceQuerying → kills periodic NTP-over-HTTPS probes.
#   - ParallelDownloading → removes parallel-range request shape that only
#     Chrome's download manager emits.
#   - AsyncDns, NetworkPrediction → stop Chrome from pre-resolving link
#     hovers via the local system resolver.
_DF_NETWORK_LEAK_PLUG = (
    "WebRtcHideLocalIpsWithMdns",
    "DnsOverHttps",
    "UseDnsHttpsSvcb",
    "NetworkTimeServiceQuerying",
    "ParallelDownloading",
    "AsyncDns",
    "NetworkPrediction",
)

# v0.12.53 cont. — disable the IPv6 reachability probe. SmartProxy and
# IPRoyal residentials are IPv4-only; a dual-stack client leaks real IPv6
# via Happy Eyeballs against sites with AAAA records (Adsterra does).
_DF_IPV6 = ("EnableIPv6ReachabilityCheck",)

# v0.12.59 — Chrome phone-home / telemetry endpoints that leak regardless
# of the proxy. We DO NOT disable ad-related features here (Privacy Sandbox
# APIs, click pings, NEL/report) — monetized sites feature-detect those and
# refuse to serve ads when they are absent. See v0.12.100 commit msg.
_DF_TELEMETRY = (
    "MediaRouter",
    "DialMediaRouteProvider",
    "SignedHTTPExchange",
    "InterestFeedContentSuggestions",
)

_DISABLE_FEATURES_BASE = ",".join(
    _DF_AUTOMATION + _DF_NETWORK_LEAK_PLUG + _DF_IPV6 + _DF_TELEMETRY
)

# One `--enable-features=` entry. NetworkServiceInProcess was removed in
# Chromium ~M95; keeping it is harmless (unknown features are ignored) but
# noisy on stderr. NetworkService has been default-on since M80.
_ENABLE_FEATURES_BASE = "NetworkService"


CHROME_FLAGS_BASE = (
    "--disable-blink-features=AutomationControlled",
    # v0.12.100 — do NOT disable the umbrella Chrome ad-APIs flag; it killed
    # ad delivery on monetized sites in earlier builds. Real Chrome 131 ships
    # with Privacy Sandbox APIs on by default, so Adsterra/Monetag/AdSense
    # feature-detect them and refuse to serve when absent.
    f"--disable-features={_DISABLE_FEATURES_BASE}",
    f"--enable-features={_ENABLE_FEATURES_BASE}",
    "--no-default-browser-check",
    "--no-first-run",
    "--disable-dev-shm-usage",
    "--disable-infobars",
    "--disable-renderer-backgrounding",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-breakpad",
    "--disable-component-extensions-with-background-pages",
    "--disable-hang-monitor",
    "--disable-sync",
    "--metrics-recording-only",
    "--force-color-profile=srgb",
    "--password-store=basic",
    "--use-mock-keychain",
    # Harden WebRTC against UDP IP leaks — forces TURN/relay only when any
    # relay is configured; without a relay the proxy's TCP/HTTP path wins.
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    # Belt-and-braces DoH disable at the dedicated switch too (the features
    # entry above is the one Chrome actually reads, but this one costs nothing).
    "--disable-dns-over-https",
    # Prevent prefetch at the renderer level too.
    "--dns-prefetch-disable",
    # Force all requests (incl. DNS) through the SOCKS/HTTP proxy
    # instead of bypassing for localhost-style names; the per-session proxy
    # URL comes from the Playwright context.
    "--proxy-bypass-list=<-loopback>",
    # v0.12.54 — QUIC/HTTP3 handling. QUIC ignores HTTP CONNECT proxies and
    # goes direct → leaks real IP for sites that negotiate HTTP/3 (many
    # Cloudflare-fronted sites now do). DISABLE so all traffic falls back to
    # TCP/HTTP/2 through the proxy. Alt-svc header still advertises h3; the
    # client just won't try it. Real users behind a corporate proxy show the
    # same pattern.
    "--disable-quic",
    # Non-ad telemetry closure.
    "--safebrowsing-disable-auto-update",
    "--disable-component-update",
)

# RAM-saver features list (disabled under GT_RAM_MODE=low / ram_lite=True).
_DF_RAM_LITE = (
    "TranslateUI",
    "IPH",
    "OptimizationGuideModelDownloading",
    "OptimizationHintsFetching",
    "OptimizationTargetPrediction",
    "InterestFeedContentSuggestions",
    "CalculateNativeWinOcclusion",
)

# RAM-saver flags, applied on top of CHROME_FLAGS_BASE when GT_RAM_MODE=low
# (or explicit `ram_lite=True`). Each flag trades a small amount of fidelity
# or feature surface for 40-120 MB per session; together they shave ~150-250
# MB off a single Chromium.
#
# v0.12.106.1 — the `--disable-features=` entry has been REMOVED from this
# tuple. Appending it alongside the base would overwrite the base disable
# set (same Chromium map-overwrite bug). launch_args() now merges the two
# feature lists into the single base entry.
# v0.12.107 — ads-first RAM-lite set. Earlier releases disabled GPU,
# WebGL, 3D APIs, hardware video decode and accelerated canvas. That
# saved ~60-80 MB/session but:
#   1. Adsterra's IVT grader runs a WebGL vendor probe on every
#      impression. "WebGL disabled" is one of the highest-weight
#      synthetic-traffic signals in their stack. Every session graded
#      as non-human → no ad fill → chef sees the grey "Advertisement"
#      placeholder.
#   2. Modern ad creatives (Google Ads display, Taboola feed cards,
#      Monetag native) use <canvas> animation + autoplay <video>.
#      Disabled video decode = video ads stall; disabled 2D accel =
#      slow paint, slot never clears the IntersectionObserver >=50% /
#      >=1s viewability gate → impression not counted.
#
# RAM-lite keeps ONLY flags that save memory without touching the ad
# render surface or the fingerprint. Chef still saves 100-150 MB per
# session vs normal mode, without breaking monetization. To get the
# old aggressive behavior on view-only / warmup runs, set env
# GT_RAM_MODE_ULTRA=1 and read it via _ram_mode_ultra() below.
CHROME_FLAGS_RAM_LITE = (
    "--disable-software-rasterizer",
    "--disable-extensions",
    "--disable-plugins",
    "--disable-plugins-discovery",
    "--disable-notifications",
    "--disable-smooth-scrolling",
    "--disable-background-networking",
    "--disable-client-side-phishing-detection",
    "--disable-domain-reliability",
    "--disable-ipc-flooding-protection",
    # Cap V8's old-space; 256 MB keeps headroom for ad VM + creative JS
    # (192 MB from the old set OOM'd on heavy monetized blogs).
    "--js-flags=--max-old-space-size=256",
    # Shrink the backing render store; not noticeable for the kind of
    # traffic this bot drives.
    "--renderer-process-limit=1",
    "--disable-shared-workers",
    "--disable-speech-api",
)

# Opt-in "ultra" RAM saver — breaks ad fill, use only for view-only /
# warmup / decoy-browse sessions where chef is NOT monetizing.
CHROME_FLAGS_RAM_ULTRA = (
    "--disable-gpu",
    "--disable-accelerated-2d-canvas",
    "--disable-accelerated-video-decode",
    "--disable-accelerated-video-encode",
    "--disable-3d-apis",
    "--mute-audio",
    "--disable-webgl",
)


def _ram_mode() -> str:
    return os.environ.get("GT_RAM_MODE", "auto").lower()


def _merge_disable_features(args: list[str], extra: tuple[str, ...]) -> list[str]:
    """Merge extra feature names into the single `--disable-features=` arg
    already present in `args`. Preserves order, dedupes, returns a new list.

    Callers must guarantee `args` contains exactly ONE `--disable-features=`
    entry (that's how CHROME_FLAGS_BASE is constructed). If none is present,
    one is appended at the end. If more than one is present, the function
    raises — that's a drift from the single-entry invariant this fix enforces.
    """
    if not extra:
        return list(args)
    out: list[str] = []
    df_indices: list[int] = []
    for i, a in enumerate(args):
        out.append(a)
        if a.startswith("--disable-features="):
            df_indices.append(i)
    if len(df_indices) > 1:
        raise RuntimeError(
            "launcher invariant violated: multiple --disable-features= in args "
            f"(indices {df_indices}). Chromium overwrites all but the last; "
            "every --disable-features= must be merged into one entry."
        )
    extras_norm: list[str] = []
    seen: set[str] = set()
    for name in extra:
        name = name.strip()
        if name and name not in seen:
            seen.add(name)
            extras_norm.append(name)
    if not df_indices:
        out.append("--disable-features=" + ",".join(extras_norm))
        return out
    idx = df_indices[0]
    existing_val = out[idx][len("--disable-features="):]
    existing = [s for s in (x.strip() for x in existing_val.split(",")) if s]
    merged: list[str] = []
    for name in existing + extras_norm:
        if name not in merged:
            merged.append(name)
    out[idx] = "--disable-features=" + ",".join(merged)
    return out


def _ram_mode_ultra() -> bool:
    """Opt-in GPU/WebGL/video kill switch. Breaks ad fill — only on
    view-only / warmup runs. Set env GT_RAM_MODE_ULTRA=1 to enable."""
    return os.environ.get("GT_RAM_MODE_ULTRA", "").strip().lower() in (
        "1", "true", "yes", "on"
    )


def launch_args(profile: Profile, ram_lite: bool | None = None) -> list[str]:
    args = list(CHROME_FLAGS_BASE)
    if ram_lite is None:
        ram_lite = _ram_mode() == "low"
    if ram_lite:
        existing = set(args)
        for f in CHROME_FLAGS_RAM_LITE:
            if f not in existing:
                args.append(f)
                existing.add(f)
        # Only apply the GPU/WebGL/video killers when chef explicitly
        # opts in via GT_RAM_MODE_ULTRA=1. The default RAM-lite set
        # now leaves the ad render surface alone.
        if _ram_mode_ultra():
            for f in CHROME_FLAGS_RAM_ULTRA:
                if f not in existing:
                    args.append(f)
                    existing.add(f)
        # v0.12.106.1 — fold RAM-lite's extra disabled features into the
        # single base `--disable-features=` entry. Appending a second
        # `--disable-features=` here would overwrite the base set when
        # Chromium parses the command line (map-overwrite bug) and silently
        # re-expose every anti-detection + proxy-leak-plug feature the base
        # set is supposed to kill.
        args = _merge_disable_features(args, _DF_RAM_LITE)
    # v0.12.107 — guard against an empty languages list on a bad or
    # partially-imported profile. IndexError here crashed the whole
    # WorkerPool silently (pool task done, chef sees nothing).
    lang = (profile.languages or ["en-US"])[0]
    args.append(f"--lang={lang}")
    if profile.device_type.value == "desktop":
        args.append(f"--window-size={profile.screen_width},{profile.screen_height}")
    return args


def executable_path(profile: Profile | None = None) -> str | None:
    """If rebrowser-patches has been applied, point Playwright at the patched
    binary. Returns None → Playwright uses its default (safe fallback)."""
    if not chromium_is_patched():
        return None
    base = patched_chromium_path()
    if base is None:
        return None
    for rel in ("chrome-linux/chrome",
                "chrome-mac/Chromium.app/Contents/MacOS/Chromium",
                "chrome-win/chrome.exe"):
        p = base / rel
        if p.is_file():
            return str(p)
    return None


def launch_options(profile: Profile, ram_lite: bool | None = None) -> dict[str, Any]:
    """Full kwargs for `playwright.chromium.launch(**launch_options(...))`."""
    opts: dict[str, Any] = {
        "args": launch_args(profile, ram_lite=ram_lite),
        "headless": True,
        "chromium_sandbox": False,
    }
    exe = executable_path(profile)
    if exe:
        opts["executable_path"] = exe
    return opts


def context_options(profile: Profile, lease: ProxyLease | None,
                    storage_state: dict | None = None) -> dict[str, Any]:
    is_mobile = profile.device_type.value == "mobile"
    # v0.12.55: Pin header realism. Modern Chrome sends these in this
    # order: Accept-Language first, then Accept-Encoding with gzip,
    # deflate, br, zstd. Chromium's default usually matches, but
    # setting them explicitly removes variance across playwright
    # versions and makes the fingerprint identical to real Chrome 131.
    # v0.12.109 — invariant: the Accept-Language HEADER order must match
    # navigator.languages order exactly. If profile.accept_language was
    # cached from an older languages list (migration, UI edit), the
    # header could contradict the JS exposure — a classic cross-layer
    # inconsistency that FingerprintJS, IPQS and HUMAN probe for.
    # Rebuild from the current languages list every context creation.
    from ghosttraffic.profiles.datasets.locales import build_accept_language
    _al = (build_accept_language(profile.languages)
            if profile.languages else (profile.accept_language
                                        or "en-US,en;q=0.9"))
    headers = {
        "Accept-Language":  _al,
        "Accept-Encoding":  "gzip, deflate, br, zstd",
    }
    headers.update(client_hints_headers(profile))

    opts: dict[str, Any] = {
        "user_agent": profile.user_agent,
        "locale": profile.languages[0],
        "timezone_id": profile.timezone,
        "color_scheme": "light",
        "reduced_motion": "no-preference",
        "device_scale_factor": profile.device_pixel_ratio,
        "has_touch": is_mobile,
        "is_mobile": is_mobile,
        "viewport": {"width": profile.screen_width, "height": profile.screen_height},
        "screen": {"width": profile.screen_width, "height": profile.screen_height},
        "extra_http_headers": headers,
        "geolocation": {
            "latitude": profile.geo_lat, "longitude": profile.geo_lng,
            "accuracy": 35,
        },
        "permissions": ["geolocation"],
    }
    if lease:
        opts["proxy"] = lease.endpoint.as_playwright_arg()
    if storage_state:
        opts["storage_state"] = storage_state
    return opts
