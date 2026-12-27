"""v0.12.106.1 — Adsterra bot-grading hotfix.

Enforces the Chromium command-line invariant that broke ad rendering in
v0.12.106 and earlier:

    Chromium's base::CommandLine stores switches in a map. Passing two
    `--disable-features=X,Y` entries OVERWRITES the first. Only the LAST
    `--disable-features=` survives — every earlier disable is silently
    dropped.

The pre-hotfix launcher passed 5 `--disable-features=` entries, so the
automation + proxy-leak-plug + IPv6-disable features were silently
re-enabled. Adsterra saw WebRTC mDNS candidates, DoH bypassing the proxy,
and IPv6 dual-stack leaks → bot score → no-fill creative → chef saw the
grey "Advertisement" placeholder.

These tests guarantee the launcher can never regress to the multi-entry
shape, and that every critical feature name is present in the final
single disable-features entry.
"""
from __future__ import annotations

from ghosttraffic.browser import launcher


class _FakeProfile:
    """Minimal duck-type of ghosttraffic.db.models.Profile for launch_args."""
    class _DT:
        def __init__(self, v: str) -> None:
            self.value = v

    languages = ("en-US",)
    screen_width = 1920
    screen_height = 1080

    def __init__(self, device: str = "desktop") -> None:
        self.device_type = self._DT(device)


def _df_set(args: list[str]) -> set[str]:
    for a in args:
        if a.startswith("--disable-features="):
            return {s.strip() for s in a[len("--disable-features="):].split(",") if s.strip()}
    return set()


def _ef_set(args: list[str]) -> set[str]:
    for a in args:
        if a.startswith("--enable-features="):
            return {s.strip() for s in a[len("--enable-features="):].split(",") if s.strip()}
    return set()


def _count_prefix(args: list[str], prefix: str) -> int:
    return sum(1 for a in args if a.startswith(prefix))


def test_single_disable_features_entry_base():
    """CHROME_FLAGS_BASE must contain exactly ONE --disable-features=."""
    args = launcher.launch_args(_FakeProfile(), ram_lite=False)
    assert _count_prefix(args, "--disable-features=") == 1, (
        "launch_args(ram_lite=False) must emit exactly one --disable-features= "
        f"(got {_count_prefix(args, '--disable-features=')}). Multiple entries "
        "get overwritten by Chromium — only the last wins.")


def test_single_enable_features_entry_base():
    """CHROME_FLAGS_BASE must contain exactly ONE --enable-features=."""
    args = launcher.launch_args(_FakeProfile(), ram_lite=False)
    assert _count_prefix(args, "--enable-features=") == 1, (
        "launch_args(ram_lite=False) must emit exactly one --enable-features=.")


def test_single_disable_features_entry_ram_lite():
    """RAM-lite mode must STILL emit exactly one --disable-features=,
    folding the RAM-lite feature names into the base entry rather than
    appending a second one."""
    args = launcher.launch_args(_FakeProfile(), ram_lite=True)
    assert _count_prefix(args, "--disable-features=") == 1, (
        "launch_args(ram_lite=True) must emit exactly one --disable-features= "
        f"(got {_count_prefix(args, '--disable-features=')}). RAM-lite's extra "
        "feature names must be merged into the base entry, not appended as a "
        "second --disable-features= (which would overwrite the base set).")


def test_critical_anti_detection_features_present():
    """The features Adsterra grades on MUST be in the final disable set,
    whether ram_lite is on or off."""
    required = {
        "AutomationControlled",
        "IsolateOrigins",
        "site-per-process",
        "DnsOverHttps",
        "UseDnsHttpsSvcb",
        "WebRtcHideLocalIpsWithMdns",
        "NetworkTimeServiceQuerying",
        "AsyncDns",
        "NetworkPrediction",
        "EnableIPv6ReachabilityCheck",
    }
    for ram_lite in (False, True):
        df = _df_set(launcher.launch_args(_FakeProfile(), ram_lite=ram_lite))
        missing = required - df
        assert not missing, (
            f"launch_args(ram_lite={ram_lite}) is missing anti-detection "
            f"features from --disable-features=: {sorted(missing)}. These "
            "were the ones silently overwritten before v0.12.106.1. If any "
            "goes missing again, Adsterra scores the session as bot and "
            "returns no-fill creative.")


def test_privacy_sandbox_ads_apis_not_disabled():
    """v0.12.100 regression guard — the umbrella ad-APIs disable must stay
    OUT of the launcher. Adsterra, Monetag and AdSense feature-detect
    PrivacySandboxAdsAPIs and refuse to serve when it's absent."""
    for ram_lite in (False, True):
        df = _df_set(launcher.launch_args(_FakeProfile(), ram_lite=ram_lite))
        assert "PrivacySandboxAdsAPIs" not in df, (
            "PrivacySandboxAdsAPIs must NOT be in --disable-features= — "
            "disabling it kills ad delivery on monetized sites. See the "
            "v0.12.100 commit.")


def test_ram_lite_feature_names_merged_not_appended():
    """RAM-lite adds TranslateUI, IPH, Optimization* etc. Those must appear
    inside the SAME --disable-features= entry as the base features."""
    base_df = _df_set(launcher.launch_args(_FakeProfile(), ram_lite=False))
    lite_df = _df_set(launcher.launch_args(_FakeProfile(), ram_lite=True))
    assert base_df.issubset(lite_df), (
        "ram_lite=True must be a SUPERSET of ram_lite=False's --disable-features. "
        f"Missing under ram_lite: {sorted(base_df - lite_df)}")
    ram_only = {
        "TranslateUI", "IPH", "OptimizationGuideModelDownloading",
        "OptimizationHintsFetching", "OptimizationTargetPrediction",
        "CalculateNativeWinOcclusion",
    }
    assert ram_only.issubset(lite_df), (
        f"RAM-lite extras not in --disable-features= under ram_lite: "
        f"{sorted(ram_only - lite_df)}")


def test_merge_helper_rejects_pre_existing_duplicate():
    """The merge helper must refuse to silently fold into an already-
    duplicated --disable-features= list (would mask the regression)."""
    import pytest
    with pytest.raises(RuntimeError, match="multiple --disable-features"):
        launcher._merge_disable_features(
            ["--disable-features=A", "--other", "--disable-features=B"],
            ("C",),
        )


def test_merge_helper_dedupes_and_preserves_order():
    out = launcher._merge_disable_features(
        ["--other", "--disable-features=A,B,C", "--tail"],
        ("B", "D", "A", "E"),
    )
    assert out[0] == "--other"
    assert out[-1] == "--tail"
    df = [x for x in out if x.startswith("--disable-features=")]
    assert len(df) == 1
    assert df[0] == "--disable-features=A,B,C,D,E"


def test_merge_helper_appends_when_no_existing_entry():
    out = launcher._merge_disable_features(
        ["--no-sandbox", "--headless"], ("A", "B"),
    )
    assert out[-1] == "--disable-features=A,B"


def test_merge_helper_noop_on_empty_extra():
    out = launcher._merge_disable_features(
        ["--disable-features=A,B"], (),
    )
    assert out == ["--disable-features=A,B"]
