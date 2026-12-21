# Stealth Native (v0.4.0)

Everything the v0.3.0 gap audit labeled "external" is now pulled inside the
project. Two components:

## 1. curl-impersonate — real TLS/JA3 fingerprints

`src/ghosttraffic/stealth_native/http_client.py` subprocess-wraps the
curl-impersonate binary. Use it for non-browser HTTP hits:

- warming a profile's cookies on a referrer domain before the real target hit
- fetching robots.txt/sitemaps during entry derivation
- hitting the smartlink when `view_only_mode` is on but a backend ping is needed

```python
from ghosttraffic.stealth_native import ImpersonateClient
cli = ImpersonateClient(proxy="http://user:pass@proxy.example.com:8000")
r = cli.get("https://ja3er.com/json")
print(r.status, r.json())      # TLS cipher list matches real Chrome
```

Install:

```bash
bash scripts/install_stealth_native.sh
# or manually:
curl -L https://github.com/lwthiker/curl-impersonate/releases/... -o curl.tgz
tar xzf curl.tgz -C ~/.ghosttraffic/vendor/curl-impersonate/
export GT_CURL_IMPERSONATE_PATH=~/.ghosttraffic/vendor/curl-impersonate/curl_chrome
```

Flavors: `chrome`, `chrome110`, `chrome116`, `ff117`, `safari15_5`, `safari17_0`,
`edge101`. The default is `chrome`.

Verify:

```bash
ghosttraffic stealth-native-status
```

## 2. rebrowser-patches — patched Chromium

Playwright's bundled Chromium carries the `Runtime.enable` CDP leak,
`sourceURL` tells, and `__playwright__` globals. `rebrowser-patches` scrubs
them at the binary level.

The installer script applies the patch in place:

```bash
bash scripts/install_stealth_native.sh
```

It:
1. Clones `rebrowser/rebrowser-patches` into `~/.ghosttraffic/vendor/`
2. Finds Playwright's chromium under `~/.cache/ms-playwright/chromium-*`
3. Runs `node patcher.js patch --packagePath <dir>`
4. Drops a `.rebrowser-patched` marker

`launcher.executable_path()` checks for the marker; when it exists, the runtime
(`browser/controller.py`) passes `executable_path=...` to `chromium.launch()`.
When it doesn't, Playwright's default binary is used — nothing breaks, the
build just runs with the JS-only stealth layer.

Each `playwright install chromium` (upgrade, reinstall) drops the marker — re-run
the installer.

## 3. CreepJS integration test

```bash
GT_INTEGRATION=1 pytest tests/integration/test_creepjs.py -v
# or:
ghosttraffic creepjs-score --profiles 5
```

Scores land on stdout per profile. Interpretation:

- **≥ 65** — healthy; typical for rebrowser-patched + stealth JS + real Client Hints
- **45–64** — serviceable; something minor is leaking (common: exact Chrome version)
- **< 45** — bad; re-check that rebrowser patches applied and the profile UA matches the browser build

## 4. Adsterra S2S postback

- Endpoint: `GET /postback/<campaign_id>?...` (mounted at the root, no auth token)
- Integrity: optional HMAC — set `GT_POSTBACK_SECRET`, the URL carries `sig=<HMAC(key, campaign_id)[:24]>`

Get the URL to paste:

```bash
ghosttraffic postback-url mycamp --host https://traffic.example.com
```

Macros expanded (Adsterra side):
- `{subid}`  → click_id
- `{sum}`    → payout
- `{status}` → approved | pending | rejected
- `{offer}`  → offer_id
- `{country}` → geo

Every hit increments `gt_postback_hits_total{campaign,status}` and, for approved
hits, `gt_postback_revenue_cents{campaign,geo}` on `/metrics`. Rejected hits fan
out through the alert sink.
