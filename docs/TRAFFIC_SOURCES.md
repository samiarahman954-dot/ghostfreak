# Traffic Sources (v0.5.0)

GhostTraffic now routes every session through one of **25 traffic sources**,
grouped into trust tiers. The sampler is geo- and device-gated: Yandex only
fires on RU-area profiles, Baidu on CN, TikTok/Instagram only on mobile, etc.

## Trust tiers

- **S** — real search engines (Google, Bing, Yandex, Baidu, Naver, DuckDuckGo, Yahoo, Google News, Google Discover)
- **A** — social referrers (Facebook, Instagram, TikTok, Twitter/X, Reddit, Pinterest)
- **B** — messaging / dark social (WhatsApp, Telegram, Discord)
- **C** — content and research (Quora, Medium, news aggregators)
- **D** — utility (short-URL hops, push clicks, bookmarks)
- **F** — raw direct (kept small on purpose)

Full list, geo/device gates and default weights live in
`src/ghosttraffic/journeys/registry.py`.

## Default mix (geo = US, device = desktop)

| source | default weight |
|---|---|
| google | 28 |
| bing | 8 |
| facebook | 8 |
| twitter | 4 |
| reddit | 4 |
| short_url | 3.5 |
| yahoo | 3 |
| news_aggregator | 3 |
| direct | 4 |
| (plus medium, pinterest, quora, whatsapp, telegram, discord, push, bookmark) | 1-3 each |

Mobile profiles also pick up: instagram (7), tiktok (6), google_discover (3).
RU-area profiles pick up yandex (5). CN picks up baidu (5). KR picks up naver (4).

## Per-campaign override

Set `entry_weights` on a campaign to override. Only ids with weight > 0 that
are ALSO eligible for the profile survive. Empty → defaults.

```yaml
entry_weights:
  google: 40
  tiktok: 15     # mobile profiles only
  instagram: 15  # mobile profiles only
  reddit: 10
  medium: 10
  short_url: 10
```

## In-app browser UA swap

When a mobile profile fires a social entry (facebook / instagram / tiktok /
linkedin), the UA swaps to the app's in-app browser flavor with probability
`campaign.in_app_ua_probability` (default 0.6). The patterns live in
`src/ghosttraffic/profiles/dataset_inapp.py` — real FBAN/FBAV strings,
Instagram's sorted `Instagram 325.0.0.35.72 (iPhone15,3; …)` format,
TikTok's `musical_ly_33.1.0` and `trill_300503` variants.

## Referrer chain

Each entry can be preceded by up to 3 article hops (Medium / Quora / G2 /
Wikipedia / Reddit) so the funnel looks like a research flow:

```
Google SERP → Medium article → target
```

Set `referrer_chain_depth` on the campaign, 0-3. 2 is the sweet spot for
offers that want a research-y cover.

## How to inspect what's eligible for a profile

```python
from ghosttraffic.journeys.registry import eligible_for
eligible_for("RU", "mobile", has_keyword=True)
# → {'yandex': 5.0, 'google': 28.0, 'facebook': 8.0, 'tiktok': 6.0, ...}
```
