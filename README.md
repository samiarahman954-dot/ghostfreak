# GhostTraffic

Human-shaped traffic engine. Generates persistent device profiles, runs them
through a stealth browser over residential proxies, drives per-campaign
journeys (Google / Bing / social / direct → target → smartlink), and pauses
itself when Adsterra metrics start looking unnatural.

## Install

```bash
pip install -e ".[redis,crypto,migrations,dev]"
playwright install chromium
cp .env.example .env     # fill in proxy + Adsterra creds

# Optional (v0.4.0): deep TLS + patched Chromium
bash scripts/install_stealth_native.sh
ghosttraffic stealth-native-status
```

## First run

```bash
ghosttraffic init-db                 # create tables
ghosttraffic generate -n 200         # populate the nursery
ghosttraffic campaign-create \
    --id demo --name "Demo" \
    --target-url https://example.com \
    --keyword "best widget 2026" \
    --placement 12345 --placement 67890
ghosttraffic plan-day demo --sessions 300
ghosttraffic run-pool --concurrency 3
```

## RAM optimization (v0.6.0)

For 8 GB machines: export `GT_RAM_MODE=low`, start the pool with
`--concurrency auto`. The RAM governor picks safe concurrency based on live
headroom; the resource blocker kills images/fonts/media to save ~200 MB per
session. Details: `docs/RAM_OPTIMIZATION.md`, status via `ghosttraffic ram-check`.

## Traffic sources (v0.5.0)

25 sources across S/A/B/C/D/F trust tiers, geo- and device-gated. Set
`entry_weights` on a campaign to override the default mix. Full catalog and
per-geo defaults: `docs/TRAFFIC_SOURCES.md`.

## Adsterra postback (v0.4.0)

```bash
ghosttraffic postback-url demo --host https://traffic.example.com
# → paste the printed URL into Adsterra > Offer > Postback URL
```

Set `GT_POSTBACK_SECRET` first if you want HMAC-signed postbacks; otherwise the
endpoint accepts anything, which is fine for local testing but not for prod.
Full details: `docs/STEALTH_NATIVE.md`.

## Commands

| command | what it does |
|---|---|
| `init-db` | create every table |
| `generate -n N` | generate N profiles into the nursery |
| `list` | show the newest profiles + per-state counts |
| `housekeep` | promote graduates, retire exhausted ones |
| `campaign-create` | save a campaign to `./.data/campaigns/<id>.yaml` |
| `campaign-list` | show every saved campaign |
| `plan-day <id>` | enqueue today's jobs on the daypart curve |
| `queue-stats` | pending / inflight / ok / err counts |
| `queue-purge` | wipe the queue |
| `run-pool` | start worker pool; drains the queue |
| `guard-sweep` | pull Adsterra now, apply pause / throttle |
| `proxy-test` | mint a lease + run the canary once |
| `fingerprint-dry-run` | derive stealth JS for the first few profiles |
| `api` | start the FastAPI the Electron UI talks to |

## Architecture

```
┌─ CLI / Electron UI ──────────── FastAPI (routes.py) ───┐
│                                                        │
│  Campaigns  ──► Planner ──► JobQueue ──► WorkerPool    │
│   (yaml)       (curve.py)   (redis or   (pool.py)      │
│                              in-mem)        │          │
│                                             ▼          │
│  Profiles  ──► Vault ──► BrowserController  Actor      │
│  (SQLite)      (acquire/   (stealth.py)     (behavior/)│
│                 release)        │                      │
│                                 ▼                      │
│                           ProxyRouter ──► Canary       │
│                           (iproyal /                   │
│                            packetstream)               │
│                                                        │
│  Adsterra ──► AdsterraClient ──► MetricsGuard ─ pause ─┘
│  API                           (ivt/ctr/cpm rules)
```

- **profiles** — persistent device identities with device/browser/fonts/GPU/
  behaviour parameters. Live in a nursery for a few days before going active.
  Retire by session count or health score.
- **browser** — Playwright Chromium, launched with every automation flag
  stripped. `stealth.py` patches `navigator.webdriver`, `plugins`,
  `languages`, battery, connection info, canvas/WebGL/audio fingerprints,
  timezone, `Intl.DateTimeFormat`, and stripped-in Selenium/WebDriver tokens.
- **behavior** — Bezier-pathed cursor, wheel-scroll + mobile swipe, WPM-driven
  typing with keyboard-neighbour typos and corrections, beta-distributed
  dwell with periodic micro-moves.
- **proxies** — IPRoyal and PacketStream providers, canary-verified before
  every session. Sticky sessions are pinned to each profile via Redis / an
  in-memory fallback.
- **scheduler** — Daypart curve shapes a day's sessions. Jobs land in a
  sorted-set queue (Redis Lua or emulated). Worker pool drains concurrently.
- **metrics** — Adsterra pull → persist → six-hour rolling evaluate.
  IVT flagged or CTR > 6% → pause. CTR warning / CPM drop / geo-concentration
  → throttle. Decisions flow back to the worker, which drops jobs for paused
  campaigns.

## Config

`config/default.yaml` holds generator weights, nursery policy and behaviour
ranges. Point `$GT_CONFIG_PATH` at another file to override. Env vars live in
`.env` — see `.env.example` for the full list.

## Layout

```
ghosttraffic/
├── pyproject.toml
├── README.md
├── .env.example
├── config/
│   └── default.yaml
├── src/ghosttraffic/
│   ├── cli.py
│   ├── config.py
│   ├── api/            FastAPI the Electron UI talks to
│   ├── browser/        Playwright launcher + stealth JS
│   ├── behavior/       Actor, mouse, scroll, read, type
│   ├── campaigns/      YAML-backed campaign store
│   ├── db/             SQLAlchemy models + session
│   ├── journeys/       planner, runner, entries/*, smartlink, target, warmup
│   ├── metrics/        Adsterra client + guard
│   ├── profiles/       generator, vault, datasets
│   ├── proxies/        router, canary, iproyal, packetstream
│   └── scheduler/      curve, planner, queue, worker, pool
├── tests/
└── ui/                 Electron + Vite + React + Tailwind
```
