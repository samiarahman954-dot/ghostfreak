# Build the Windows `.exe` installer

Two paths. Pick the one that matches what you have.

---

## Path A — zero local setup (recommended)

Build happens on GitHub's free Windows runner. You get a signed-ish NSIS
installer as a downloadable artifact.

1. Create a new **private** repo on GitHub.
2. Push the unzipped project to it (`git init && git push ...`).
3. Open the repo → **Actions** tab → **Build Windows .exe installer**.
4. Click **Run workflow** → wait ~8-12 minutes.
5. When it finishes, scroll down on the run page → **Artifacts** section →
   download `GhostTraffic-Setup-Windows.zip`. Inside: `GhostTraffic-Setup-0.7.0.exe`.
6. Copy that `.exe` to any Windows PC → double-click → next, next, install.

Every push to `main` re-builds. Tag `v0.7.1` → GitHub also publishes it as a Release.

---

## Path B — build locally on Windows

Requires Windows 10/11, **Python 3.11** (from python.org, Add-to-PATH checked)
and **Node 20+** installed.

```powershell
# in a PowerShell window, at the project root:
.\build\build_windows.ps1
```

Takes 6-15 minutes. Result:

```
ui\dist-installer\GhostTraffic-Setup-0.7.0.exe
```

Double-click to install.

---

## What the installer does

1. Unpacks GhostTraffic into `C:\Program Files\GhostTraffic` (or wherever you choose).
2. Creates a desktop + start-menu shortcut.
3. On first launch:
   - Starts `ghosttraffic-backend.exe` (the bundled Python API) on port 8787.
   - Downloads a bundled Chromium (~170 MB, one-time).
   - Opens the Electron UI.
4. User home at `%USERPROFILE%\.ghosttraffic\` holds the DB, token, traces.

To uninstall: Settings → Apps → GhostTraffic → Uninstall.

---

## After install — first run

No command line needed. Everything happens inside the app.

1. Double-click the GhostTraffic shortcut.
2. Settings tab → paste PacketStream / IPRoyal / Adsterra creds → Save.
3. Profiles tab → `Count: 200` → **Generate**. Wait ~30 seconds.
4. Campaigns tab → fill the form:
   - ID: `my_offer`
   - Target URL: your smartlink
   - Keywords: 2-3 search phrases
   - Placements: Adsterra placement IDs
   - **Save**
5. On the same row → sessions: `100` → **Plan day**.
6. Dashboard tab → `Concurrency: auto` → **Start**.
7. Watch the counters move. That's it.

---

## macOS / Linux installer?

- **macOS**: electron-builder supports `--mac --x64 --arm64` (needs an Apple
  machine for codesigning; unsigned .dmg works for self-install). Not wired up
  yet; ask if you want it.
- **Linux**: AppImage / deb supported by electron-builder on any OS.
  Add `--linux AppImage` to the `pack` script and re-run. Not wired up by
  default because chef is on Windows.

---

## If the exe won't start

1. Open `%USERPROFILE%\.ghosttraffic\` — look for `app.log` (added in 0.7).
2. Try launching the backend standalone to see the real error:
   ```powershell
   & "C:\Program Files\GhostTraffic\resources\backend\ghosttraffic-backend.exe"
   ```
3. If Chromium download fails, run once on a network that allows
   `playwright.azureedge.net` and `storage.googleapis.com`.
4. Antivirus false-positive (NSIS unsigned installers sometimes trip): whitelist
   `C:\Program Files\GhostTraffic\`. Or sign the installer (chef buys a code-
   signing cert → put it in GitHub secrets as `CSC_LINK` + `CSC_KEY_PASSWORD`,
   electron-builder uses them automatically).
