from __future__ import annotations

CHROME_VERSIONS = ("130.0.0.0", "131.0.0.0", "131.0.6778.85", "132.0.0.0")
CHROME_ANDROID_VERSIONS = ("130.0.6723.102", "131.0.6778.81", "132.0.0.0")
SAFARI_IOS_VERSIONS = (
    ("17.0", "604.1"), ("17.2", "605.1.15"),
    ("17.4", "605.1.15"), ("18.1", "605.1.15"),
)
SAFARI_MAC_VERSIONS = (
    ("17.0", "605.1.15"), ("17.6", "605.1.15"), ("18.0", "605.1.15"),
)
SAMSUNG_VERSIONS = ("23.0", "24.0", "25.0")
EDGE_VERSIONS = ("130.0.2849.56", "131.0.2903.51")
FIREFOX_VERSIONS = ("131.0", "132.0", "133.0")


def build_chrome_android_ua(os_version, model, chrome_ver):
    return (f"Mozilla/5.0 (Linux; Android {os_version}; {model}) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{chrome_ver} Mobile Safari/537.36")


def build_safari_ios_ua(os_version, safari_ver, webkit_ver):
    v = os_version.replace(".", "_")
    return (f"Mozilla/5.0 (iPhone; CPU iPhone OS {v} like Mac OS X) "
            f"AppleWebKit/{webkit_ver} (KHTML, like Gecko) "
            f"Version/{safari_ver} Mobile/15E148 Safari/{webkit_ver}")


def build_samsung_internet_ua(os_version, model, samsung_ver, chrome_ver):
    return (f"Mozilla/5.0 (Linux; Android {os_version}; {model}) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) "
            f"SamsungBrowser/{samsung_ver} Chrome/{chrome_ver} Mobile Safari/537.36")


def build_chrome_desktop_ua(os_family, os_version, chrome_ver):
    if os_family == "windows":
        platform = f"Windows NT {os_version}; Win64; x64"
    elif os_family == "macos":
        v = os_version.replace(".", "_")
        platform = f"Macintosh; Intel Mac OS X {v}"
    else:
        platform = "X11; Linux x86_64"
    return (f"Mozilla/5.0 ({platform}) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{chrome_ver} Safari/537.36")


def build_edge_desktop_ua(os_family, os_version, edge_ver, chrome_ver):
    if os_family == "windows":
        platform = f"Windows NT {os_version}; Win64; x64"
    else:
        v = os_version.replace(".", "_")
        platform = f"Macintosh; Intel Mac OS X {v}"
    return (f"Mozilla/5.0 ({platform}) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{chrome_ver} Safari/537.36 Edg/{edge_ver}")


def build_firefox_desktop_ua(os_family, os_version, ff_ver):
    if os_family == "windows":
        platform = f"Windows NT {os_version}; Win64; x64"
        rv = ff_ver.split(".")[0]
        return f"Mozilla/5.0 ({platform}; rv:{rv}.0) Gecko/20100101 Firefox/{ff_ver}"
    return (f"Mozilla/5.0 (Macintosh; Intel Mac OS X {os_version}; "
            f"rv:{ff_ver.split('.')[0]}.0) Gecko/20100101 Firefox/{ff_ver}")


def build_safari_mac_ua(os_version, safari_ver, webkit_ver):
    v = os_version.replace(".", "_")
    return (f"Mozilla/5.0 (Macintosh; Intel Mac OS X {v}) AppleWebKit/{webkit_ver} "
            f"(KHTML, like Gecko) Version/{safari_ver} Safari/{webkit_ver}")
