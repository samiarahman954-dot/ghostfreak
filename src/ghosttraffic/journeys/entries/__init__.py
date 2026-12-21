"""Entry sources + the central registry. Each entry is an async coroutine with
signature `(actor, *, keyword=..., target_url=..., target_hostname=..., rng=...)`.
Not every entry uses every kwarg — unused ones are swallowed by `**_`.

The registry is the single source of truth: it maps a source id to the
coroutine, plus a per-source `SourceSpec` that says which geo/device profiles
it is valid for, and the default trust-weight."""

from .bing import enter_via_bing
from .direct import enter_direct
from .google import enter_via_google
from .social import enter_via_social
from .yandex import enter_via_yandex
from .baidu import enter_via_baidu
from .naver import enter_via_naver
from .duckduckgo import enter_via_duckduckgo
from .yahoo import enter_via_yahoo
from .facebook import enter_via_facebook
from .instagram import enter_via_instagram
from .tiktok import enter_via_tiktok
from .twitter import enter_via_twitter
from .reddit import enter_via_reddit
from .pinterest import enter_via_pinterest
from .quora import enter_via_quora
from .medium import enter_via_medium
from .whatsapp import enter_via_whatsapp
from .telegram import enter_via_telegram
from .discord import enter_via_discord
from .short_url import enter_via_short_url
from .push import enter_via_push
from .news_aggregator import enter_via_news_aggregator
from .bookmark import enter_via_bookmark
from .google_news import enter_via_google_news
from .google_discover import enter_via_google_discover


ENTRY_REGISTRY = {
    # legacy names kept for back-compat with v0.4.0 planners
    "google":            enter_via_google,
    "bing":              enter_via_bing,
    "social":            enter_via_social,
    "direct":            enter_direct,
    # v0.5.0 full catalog
    "yandex":            enter_via_yandex,
    "baidu":             enter_via_baidu,
    "naver":             enter_via_naver,
    "duckduckgo":        enter_via_duckduckgo,
    "yahoo":             enter_via_yahoo,
    "google_news":       enter_via_google_news,
    "google_discover":   enter_via_google_discover,
    "facebook":          enter_via_facebook,
    "instagram":         enter_via_instagram,
    "tiktok":            enter_via_tiktok,
    "twitter":           enter_via_twitter,
    "reddit":            enter_via_reddit,
    "pinterest":         enter_via_pinterest,
    "quora":             enter_via_quora,
    "medium":            enter_via_medium,
    "whatsapp":          enter_via_whatsapp,
    "telegram":          enter_via_telegram,
    "discord":           enter_via_discord,
    "short_url":         enter_via_short_url,
    "push":              enter_via_push,
    "news_aggregator":   enter_via_news_aggregator,
    "bookmark":          enter_via_bookmark,
}


__all__ = ["ENTRY_REGISTRY"] + sorted(
    [n for n in globals() if n.startswith("enter_")]
)
