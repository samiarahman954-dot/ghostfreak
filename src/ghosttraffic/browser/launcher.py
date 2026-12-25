from __future__ import annotations

import os
from typing import Any

from ghosttraffic.browser.stealth import client_hints_headers
from ghosttraffic.db.models import Profile
from ghosttraffic.proxies.models import ProxyLease
from ghosttraffic.stealth_native import chromium_is_patched, patched_chromium_path


CHROME_FLAGS_BASE = (
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process,AutomationControlled,"
    "PrivacySandboxAdsAPIs",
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
    "--enable-features=NetworkService,NetworkServiceInProcess",
    # Harden WebRTC against UDP IP leaks — forces TURN/relay only when any
    # relay is configured; without a relay the proxy's TCP/HTTP path wins.
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    # v0.12.53: close remaining network-layer leaks.
    #
    # WebRtcHideLocalIpsWithMdns — Chrome hides local IPs behind .local
    # mDNS names which some anti-bot graders still read as "WebRTC
    # candidate present". Turning the feature off keeps the WebRTC
    # candidate list empty-shaped and matches a real user on a
    # corporate network where mDNS is blocked.
    #
    # DnsOverHttps — Chrome's built-in DoH bypasses the proxy for
    # name resolution. Disabled → DNS goes through the proxy's CONNECT
    # (same network path as the request) so the DNS server never sees
    # chef's real IP.
    #
    # NetworkTimeServiceQuerying — periodic NTP-over-HTTPS probes that
    # leak the real IP; not something a normal user triggers manually.
    #
    # NetworkServicePredictor + DnsPrefetch disable — stop Chrome from
    # pre-resolving link hovers with the local resolver.
    "--disable-features=WebRtcHideLocalIpsWithMdns,DnsOverHttps,"
    "NetworkTimeServiceQuerying,UseDnsHttpsSvcb,ParallelDownloading",
    "--disable-dns-over-https",
    "--disable-features=AsyncDns,NetworkPrediction",
    # Prevent prefetch at the renderer level too.
    "--dns-prefetch-disable",
    # Force all requests (incl. DNS) through the SOCKS/HTTP proxy
    # instead of bypassing for localhost-style names; the actual
    # per-session proxy URL comes from the Playwright context.
    "--proxy-bypass-list=<-loopback>",
    # Disable IPv6 at the network stack level. SmartProxy is IPv4-only
    # and a dual-stack client can leak the real IPv6 via a parallel
    # Happy-Eyeballs race.
    "--disable-features=EnableIPv6ReachabilityCheck",
    # v0.12.54: QUIC/HTTP3 handling. Modern Chrome has QUIC enabled
    # by default. But QUIC ignores HTTP CONNECT proxies and goes
    # direct → leaks real IP for sites that negotiate HTTP/3 (many
    # Cloudflare-fronted sites now do). So we DISABLE QUIC here so
    # all traffic falls back to TCP/HTTP/2 through the proxy. This
    # is a controlled fingerprint trade: the alt-svc header will say
    # "server supports h3" but client won't try it. Real users
    # behind a corporate proxy show the same pattern — this matches,
    # it's not a bot signal.
    "--disable-quic",
    # v0.12.59 — site-triggered reporting + Chrome phone-home closure.
    # background-networking already catches Chrome's OWN uploads
    # (crash, sync, component update, translate). The flags below
    # close SITE-INITIATED emissions: a site sets Reporting-Endpoints
    # / NEL headers → the browser would otherwise POST reports
    # separately; a site uses <a ping=> → the browser fires extra
    # pings; a site calls Topics / Fledge / Attribution → the
    # browser emits ad-tech data. All disabled.
    "--no-pings",
    "--safebrowsing-disable-auto-update",
    "--disable-component-update",
    "--disable-features=NetworkErrorLogging,Reporting,"
    "InterestGroupStorage,BrowsingTopics,"
    "FledgeInterestGroupAPI,AttributionReporting,"
    "MediaRouter,DialMediaRouteProvider,"
    "SearchSuggest,SignedHTTPExchange,"
    "InterestFeedContentSuggestions",
)

# RAM-saver flags, applied on top of CHROME_FLAGS_BASE when GT_RAM_MODE=low
# (or explicit `ram_lite=True`). Each flag trades a small amount of fidelity
# or feature surface for 40-120 MB per session; together they shave ~150-250
# MB off a single Chromium.
CHROME_FLAGS_RAM_LITE = (
    "--disable-gpu",                     # no GPU process (~60 MB)
    "--disable-software-rasterizer",
    "--disable-accelerated-2d-canvas",
    "--disable-accelerated-video-decode",
    "--disable-accelerated-video-encode",
    "--disable-3d-apis",                 # disables WebGL rendering path
    "--disable-extensions",
    "--disable-plugins",
    "--disable-plugins-discovery",
    "--mute-audio",
    "--disable-notifications",
    "--disable-smooth-scrolling",
    "--disable-background-networking",
    "--disable-client-side-phishing-detection",
    "--disable-domain-reliability",
    "--disable-features=TranslateUI,IPH,OptimizationGuideModelDownloading,"
    "OptimizationHintsFetching,OptimizationTargetPrediction,"
    "InterestFeedContentSuggestions,CalculateNativeWinOcclusion",
    "--disable-ipc-flooding-protection",
    # Cap V8's old-space; 192 MB is enough for most ad pages and saves a
    # large tail-of-heap allocation.
    "--js-flags=--max-old-space-size=192",
    # Shrink the backing render store; not noticeable for the kind of
    # traffic this bot drives.
    "--renderer-process-limit=1",
    "--disable-shared-workers",
    "--disable-speech-api",
    "--disable-webgl",                   # overrides the stealth WebGL patch
    # on soft targets. If the target checks WebGL, switch to normal mode.
)


def _ram_mode() -> str:
    return os.environ.get("GT_RAM_MODE", "auto").lower()


def launch_args(profile: Profile, ram_lite: bool | None = None) -> list[str]:
    args = list(CHROME_FLAGS_BASE)
    if ram_lite is None:
        ram_lite = _ram_mode() == "low"
    if ram_lite:
        # Dedupe with base and strip the WebGL stealth override — RAM-lite
        # explicitly turns WebGL off, which the stealth JS layer handles.
        existing = set(args)
        for f in CHROME_FLAGS_RAM_LITE:
            if f not in existing:
                args.append(f)
                existing.add(f)
    args.append(f"--lang={profile.languages[0]}")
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
    headers = {
        "Accept-Language":  profile.accept_language,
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
