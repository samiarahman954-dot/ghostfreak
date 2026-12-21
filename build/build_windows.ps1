#!/usr/bin/env pwsh
# One-shot Windows build. Runs on a Windows machine with Python 3.11+ and
# Node 20+ installed. Produces: ui/dist-installer/GhostTraffic-Setup-<ver>.exe
#
# Usage (PowerShell in the project root):
#   .\build\build_windows.ps1
#
# What it does:
#   1. pip install project + dev deps + pyinstaller
#   2. playwright install chromium       (so the chromium is cached locally)
#   3. pyinstaller build\backend.spec    → dist\ghosttraffic-backend\
#   4. copy that to dist-backend\        (electron-builder's extraResources)
#   5. cd ui && npm ci
#   6. npm run build:renderer            → ui\renderer-dist\
#   7. npx electron-builder --win --x64  → ui\dist-installer\*.exe

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $root

Write-Host "`n=== [1/7] python deps ==="
python -m pip install --upgrade pip wheel
python -m pip install -e ".[redis,crypto,migrations,dev]"
python -m pip install pyinstaller==6.*

Write-Host "`n=== [2/7] playwright chromium ==="
python -m playwright install chromium

Write-Host "`n=== [3/7] pyinstaller: backend exe ==="
if (Test-Path "build\dist") { Remove-Item -Recurse -Force "build\dist" }
python -m PyInstaller --clean --noconfirm --distpath build\dist `
    --workpath build\work build\backend.spec

Write-Host "`n=== [4/7] stage backend for electron-builder ==="
if (Test-Path "dist-backend") { Remove-Item -Recurse -Force "dist-backend" }
Copy-Item -Recurse "build\dist\ghosttraffic-backend" "dist-backend"

Write-Host "`n=== [5/7] npm install ==="
Push-Location ui
npm ci

Write-Host "`n=== [6/7] vite build ==="
npm run build:renderer

Write-Host "`n=== [7/7] electron-builder ==="
npx electron-builder --win --x64 --publish never
Pop-Location

Write-Host "`nBUILD OK. Installer at: ui\dist-installer\"
Get-ChildItem ui\dist-installer\*.exe | Format-Table Name, Length, LastWriteTime
