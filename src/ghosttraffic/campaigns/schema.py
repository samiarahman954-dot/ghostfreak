from __future__ import annotations

from pydantic import BaseModel, Field


class Campaign(BaseModel):
    id: str
    name: str
    target_url: str
    target_hostname: str
    # 0.3.0: multi-URL rotation — target_url is kept as the primary, these
    # are added to the rotation pool when non-empty.
    target_urls_extra: list[str] = Field(default_factory=list)
    # v0.12.109 — backup targets. When the primary target_url hits a
    # block-page (DataDome, PerimeterX, Cloudflare blocked, Akamai
    # bot-wall) three times consecutively, the runner auto-promotes
    # the first backup to primary and keeps going. Prevents one burnt
    # site from killing the whole campaign.
    backup_target_urls: list[str] = Field(default_factory=list)
    # Consecutive block-page hits before auto-promotion (0 disables).
    backup_promote_threshold: int = 3

    smartlink_selector: str | None = None
    smartlink_url: str | None = None
    target_keywords: list[str] = Field(default_factory=list)
    serp_find_by_hostname: bool = True
    # entry_weights accepts any v0.5.0 registry id (google, bing, yandex,
    # baidu, naver, duckduckgo, yahoo, google_news, google_discover,
    # facebook, instagram, tiktok, twitter, reddit, pinterest, quora,
    # medium, whatsapp, telegram, discord, short_url, push, bookmark,
    # news_aggregator, direct). Unknown ids are ignored. Weights are
    # relative; no normalization required.
    entry_weights: dict[str, float] = Field(default_factory=dict)
    # If a social entry fires on a mobile profile, swap the UA to the
    # app's in-app browser flavor with this probability.
    in_app_ua_probability: float = 0.60
    warmup_enabled: bool = True
    warmup_sites_min: int = 1
    warmup_sites_max: int = 1
    target_dwell_seconds_min: int = 90
    target_dwell_seconds_max: int = 300
    # v0.12.108 — organic publisher CTR sits at 0.5-2.5%. The old 0.60
    # default fired a smartlink click on 60% of sessions → >6% CTR →
    # MetricsGuard pause within the first sweep → account quality
    # review by Adsterra within 2 weeks. 0.02 is the sweet spot for
    # "looks like a normally-converting blog".
    smartlink_click_probability: float = 0.02
    # v0.12.108 — bounce rate. Real publisher traffic has ~30-55% of
    # visitors who land, don't scroll past the first viewport, and
    # leave within 15 seconds. The old pipeline ran every session to
    # full dwell → 100% engagement rate shape → classic bot signal.
    # Runner picks a random 0..1 vs this on each session; if below,
    # the session exits after 3-14 seconds without any click.
    bounce_probability: float = 0.35
    max_sessions_per_day: int = 1000
    geo_allowlist: list[str] = Field(
        default_factory=lambda: ["US", "GB", "CA", "AU", "DE"]
    )
    device_allowlist: list[str] = Field(
        default_factory=lambda: ["mobile", "desktop"]
    )
    active_hours_utc: list[int] = Field(
        default_factory=lambda: list(range(6, 24))
    )
    adsterra_placement_ids: list[str] = Field(default_factory=list)
    # v0.12.109 — multi-publisher support. Tag each campaign with which
    # Adsterra publisher account it belongs to; AdsterraClient looks up
    # the per-tenant API key at ADSTERRA_API_KEY_{TENANT_UPPER} and
    # falls back to the shared ADSTERRA_API_KEY when unset. Lets chef
    # run 3-5 publisher accounts in parallel, swap tenant when one
    # goes into quality review without downtime on the others.
    publisher_tenant: str | None = None
    # v0.12.110 — niche for traffic-curve selection. Picks the realistic
    # hour-of-day shape for the campaign's content category. One of:
    # generic, gaming, finance, news, entertainment, shopping, adult.
    # Default "generic" keeps the legacy blog curve.
    niche: str = "generic"

    # 0.3.0: budget caps
    daily_session_cap: int | None = None       # hard daily stop
    daily_revenue_cap: float | None = None     # pause when est. revenue reached
    daily_impression_cap: int | None = None

    # 0.3.0: failure cooldown
    cooldown_fail_threshold: int = 10          # consecutive worker failures
    cooldown_minutes: int = 30

    # 0.3.0: funnel + behaviour mode
    funnel_steps: list[dict] = Field(default_factory=list)
    view_only_mode: bool = False               # no CTAs, no hovers over links
    tab_switch_probability: float = 0.15       # mid-session tab-switch sim
    revisit_schedule_days: list[int] = Field(default_factory=list)  # e.g. [3,7]

    # 0.3.0: referrer chain depth (0..3 extra hops before entering target)
    referrer_chain_depth: int = 0

    enabled: bool = True
