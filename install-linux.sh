#!/usr/bin/env bash
set -Eeuo pipefail

REPO_URL="https://github.com/git123hub496/WM-Web-Machine-.git"
SOURCE_DIR="$HOME/.local/share/avm/source"
BUILD_DIR="$SOURCE_DIR"
APP_DIR="$HOME/.local/opt/avm"
mkdir -p "$HOME/.local/share/avm" "$APP_DIR"

say() { printf '\n[AVM] %s\n' "$*"; }
fail() { echo "[AVM] ERROR: $*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || fail "curl is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
command -v git >/dev/null 2>&1 || fail "git is required. Install it with: sudo apt install git"

# Prefer a published Debian package when one actually exists.
say "Checking GitHub Releases for a ready-made AVM package..."
RELEASE_JSON="$(curl -fsSL "https://api.github.com/repos/git123hub496/WM-Web-Machine-/releases/latest" 2>/dev/null || true)"
ASSET_URL=""
if [[ -n "$RELEASE_JSON" ]]; then
  ASSET_URL="$(printf '%s' "$RELEASE_JSON" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(next((a["browser_download_url"] for a in d.get("assets",[]) if a["name"].lower().endswith(".deb")), ""))' 2>/dev/null || true)"
fi

if [[ -n "$ASSET_URL" ]]; then
  PKG="$APP_DIR/$(basename "$ASSET_URL")"
  say "Downloading published package..."
  curl -fL "$ASSET_URL" -o "$PKG"
  say "Installing AVM..."
  sudo apt install -y "$PKG"
  say "Launching AVM..."
  (command -v avm >/dev/null 2>&1 && avm) || (gtk-launch avm 2>/dev/null || true)
  exit 0
fi

say "No Linux release package is published yet. Building AVM from GitHub source instead."
if [[ ! -d "$SOURCE_DIR/.git" ]]; then
  git clone "$REPO_URL" "$SOURCE_DIR" || fail "Could not clone the AVM repository."
else
  git -C "$SOURCE_DIR" pull --ff-only || fail "Could not update the AVM source checkout."
fi

if ! command -v npm >/dev/null 2>&1 || ! command -v node >/dev/null 2>&1 || ! python3 -m venv --help >/dev/null 2>&1; then
  say "Installing build prerequisites (Node.js, npm, Python venv, compiler tools)..."
  if command -v sudo >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y nodejs npm python3-venv python3-pip build-essential
  else
    fail "Install nodejs, npm, python3-venv, python3-pip, and build-essential, then rerun this command."
  fi
fi

python3 -m venv "$SOURCE_DIR/.build-venv" || fail "Could not create Python build environment. Install the matching python3.X-venv package and rerun."
"$SOURCE_DIR/.build-venv/bin/python" -m pip install --upgrade pip
"$SOURCE_DIR/.build-venv/bin/python" -m pip install -r "$SOURCE_DIR/requirements.txt" pyinstaller
cd "$SOURCE_DIR"
source "$SOURCE_DIR/.build-venv/bin/activate"
npm install
npm run dist || fail "AVM desktop build failed. Scroll up for the first build error."

DEB="$(find "$SOURCE_DIR/release" -maxdepth 1 -type f -name '*.deb' -print -quit)"
[[ -n "$DEB" ]] || fail "The build completed but no .deb package was produced."
say "Installing built AVM package: $(basename "$DEB")"
sudo apt install -y "$DEB"
say "Launching AVM..."
if command -v avm >/dev/null 2>&1; then
  avm
else
  gtk-launch avm 2>/dev/null || true
fi
