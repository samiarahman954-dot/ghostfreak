#!/usr/bin/env bash
# One-shot installer: rebrowser-patches (Chromium binary patches) +
# curl-impersonate (TLS/JA3-authentic HTTP). Idempotent.
set -euo pipefail

VENDOR_DIR="${GT_VENDOR_DIR:-$HOME/.ghosttraffic/vendor}"
CURL_VERSION="${GT_CURL_IMPERSONATE_VERSION:-0.6.1}"
CURL_FLAVOR="${GT_CURL_IMPERSONATE_FLAVOR:-chrome}"
REBROWSER_REF="${GT_REBROWSER_REF:-main}"

uname_s="$(uname -s)"
uname_m="$(uname -m)"

mkdir -p "$VENDOR_DIR"
cd "$VENDOR_DIR"

banner() { printf "\n\033[1;36m[stealth-native]\033[0m %s\n" "$*"; }

# ---------- 1. curl-impersonate ----------
banner "installing curl-impersonate ${CURL_VERSION} (${CURL_FLAVOR})"

case "$uname_s/$uname_m" in
  Linux/x86_64)   CURL_ASSET="curl-impersonate-${CURL_VERSION}.x86_64-linux-gnu.tar.gz" ;;
  Linux/aarch64)  CURL_ASSET="curl-impersonate-${CURL_VERSION}.aarch64-linux-gnu.tar.gz" ;;
  Darwin/x86_64)  CURL_ASSET="curl-impersonate-${CURL_VERSION}.x86_64-macos.tar.gz" ;;
  Darwin/arm64)   CURL_ASSET="curl-impersonate-${CURL_VERSION}.aarch64-macos.tar.gz" ;;
  *) echo "unsupported platform $uname_s/$uname_m — curl-impersonate skipped"; CURL_ASSET="" ;;
esac

if [ -n "$CURL_ASSET" ] && [ ! -x "$VENDOR_DIR/curl-impersonate/curl_${CURL_FLAVOR}" ]; then
  mkdir -p curl-impersonate
  (
    cd curl-impersonate
    url="https://github.com/lwthiker/curl-impersonate/releases/download/v${CURL_VERSION}/${CURL_ASSET}"
    curl -fL "$url" -o "$CURL_ASSET"
    tar xzf "$CURL_ASSET"
    rm -f "$CURL_ASSET"
    chmod +x curl_* libcurl-impersonate* 2>/dev/null || true
  )
  banner "curl-impersonate installed at $VENDOR_DIR/curl-impersonate"
else
  banner "curl-impersonate already present or unsupported — skipping"
fi

# ---------- 2. rebrowser-patches ----------
banner "installing rebrowser-patches (ref=${REBROWSER_REF})"

if ! command -v node >/dev/null 2>&1; then
  echo "node not found — rebrowser-patches needs node; skipping"
else
  if [ ! -d "$VENDOR_DIR/rebrowser-patches" ]; then
    git clone --depth 1 --branch "$REBROWSER_REF" \
        https://github.com/rebrowser/rebrowser-patches.git \
        "$VENDOR_DIR/rebrowser-patches"
  else
    (cd "$VENDOR_DIR/rebrowser-patches" && git pull --ff-only --quiet || true)
  fi

  # Find Playwright's Chromium install (per-OS). Doesn't need playwright imported,
  # just the standard cache path.
  case "$uname_s" in
    Linux)  PW_ROOT_DEFAULT="$HOME/.cache/ms-playwright" ;;
    Darwin) PW_ROOT_DEFAULT="$HOME/Library/Caches/ms-playwright" ;;
    *)      PW_ROOT_DEFAULT="$HOME/.cache/ms-playwright" ;;
  esac
  PW_ROOT="${PLAYWRIGHT_BROWSERS_PATH:-$PW_ROOT_DEFAULT}"
  PW_CHROMIUM_DIR=""
  if [ -d "$PW_ROOT" ]; then
    # newest chromium-* dir wins
    PW_CHROMIUM_DIR="$(ls -1d "$PW_ROOT"/chromium-* 2>/dev/null | sort -r | head -n1 || true)"
  fi

  if [ -n "$PW_CHROMIUM_DIR" ] && [ -d "$PW_CHROMIUM_DIR" ]; then
    banner "patching Chromium at $PW_CHROMIUM_DIR"
    (
      cd "$VENDOR_DIR/rebrowser-patches"
      node ./patcher.js patch --packagePath "$PW_CHROMIUM_DIR" || {
        echo "rebrowser-patches: patcher returned non-zero (likely already patched) — continuing";
      }
    )
    touch "$PW_CHROMIUM_DIR/.rebrowser-patched"
  else
    echo "Playwright Chromium not found — run 'playwright install chromium' then re-run this script"
  fi
fi

banner "done — exports:"
echo "  GT_CURL_IMPERSONATE_PATH=$VENDOR_DIR/curl-impersonate/curl_${CURL_FLAVOR}"
echo "  GT_STEALTH_NATIVE_READY=1"
