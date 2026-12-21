# RAM Optimization (v0.6.0)

Built for 8 GB hosts. Three layers, each independently tunable.

## 1. RAM governor (`resource_governor.py`)

Live budget-check before the pool spawns another worker. `psutil`-backed; falls
back to a conservative 2 GB estimate if psutil isn't installed.

**Modes (via `GT_RAM_MODE`):**

| mode | per_session_mb | safety_buffer | recommended on 8 GB |
|---|---|---|---|
| `low` | 300 | 768 MB | 5-7 sessions |
| `normal` (default) | 400 | 512 MB | 4-6 sessions |
| `high` | 600 | 256 MB | 3-4 sessions |
| `auto` | 400 | 512 MB | auto-picks |

Fine-grained env overrides: `GT_RAM_PER_SESSION_MB`,
`GT_RAM_RESERVE_APP_MB`, `GT_RAM_SAFETY_BUFFER_MB`, `GT_RAM_HARD_CAP`.

```bash
ghosttraffic ram-check
```

## 2. Chromium launch flags (`launcher.py`)

When `GT_RAM_MODE=low`, these flags apply in addition to the base set:

- `--disable-gpu`, `--disable-software-rasterizer`, `--disable-accelerated-*`
- `--disable-3d-apis`, `--disable-webgl` — WebGL fingerprint stealth still
  works (stealth JS layer provides the string values), but 3D rendering is off
- `--mute-audio`, `--disable-notifications`, `--disable-plugins`,
  `--disable-extensions`
- `--js-flags=--max-old-space-size=192` — caps V8 heap at 192 MB
- `--renderer-process-limit=1`
- `--disable-smooth-scrolling`, `--disable-background-networking`,
  `--disable-features=TranslateUI,IPH,OptimizationGuideModelDownloading,...`

Typical savings: **~150-250 MB per session.**

## 3. Resource blocker (`resource_blocker.py`)

Playwright route-level blocker. Three modes via `GT_RESOURCE_BLOCK_MODE`:

- `off` — load everything
- `balanced` — images (served as 1x1 PNG), fonts, media abort
- `aggressive` — also blocks stylesheets + `other` (3rd-party XHR)

Images are *served* as a 1x1 transparent PNG rather than aborted — the DOM
still has the `<img>` element so `document.images[*]` probes return non-zero
counts. Fonts and media are aborted outright.

Typical savings on an ad-heavy page: **~80-200 MB per session, ~90% bandwidth.**

## Combined effect on 8 GB

With `GT_RAM_MODE=low` + `GT_RESOURCE_BLOCK_MODE=balanced`:

| | before | after |
|---|---|---|
| RAM per session | 550-700 MB | 280-350 MB |
| Safe concurrency | 1-2 | 5-7 |
| Bandwidth per session | 15-40 MB | 1.5-5 MB |

## When NOT to use `low`

- Target checks `document.images[i].naturalWidth > 0` AND fails the session
  on dummy pixels (rare — most ad networks don't)
- Target requires WebGL rendering (not just WebGL fingerprint — the actual
  canvas pixels). If so, use `normal` or `high`.

## Prometheus series exposed

- `gt_ram_available_mb` — live headroom
- `gt_ram_recommended_concurrency` — what the governor would pick now
- `gt_inflight_sessions` — sessions running right now

Plot `gt_inflight_sessions` vs `gt_ram_recommended_concurrency` in Grafana;
when inflight approaches recommended, the governor is about to start denying.
