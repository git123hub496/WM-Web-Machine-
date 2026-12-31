#!/usr/bin/env bash
set -euo pipefail
REPO="git123hub496/WM-Web-Machine-"
API="https://api.github.com/repos/$REPO/releases/latest"
command -v curl >/dev/null || { echo "Install curl first."; exit 1; }
command -v python3 >/dev/null || { echo "Install Python 3 first."; exit 1; }
ASSET_URL="$(curl -fsSL "$API" | python3 -c 'import json,sys; d=json.load(sys.stdin); xs=[a["browser_download_url"] for a in d.get("assets",[]) if a["name"].lower().endswith((".appimage",".deb"))]; print(next((u for u in xs if u.lower().endswith(".deb")), next((u for u in xs if u.lower().endswith(".appimage")), "")))')"
if [[ -z "$ASSET_URL" ]]; then
  echo "No AVM release package exists yet. Build a release from a v* GitHub tag, then rerun this installer."
  exit 1
fi
mkdir -p "$HOME/.local/opt/avm" "$HOME/.local/bin"
FILE="$HOME/.local/opt/avm/$(basename "$ASSET_URL")"
curl -fL "$ASSET_URL" -o "$FILE"
if [[ "$FILE" == *.AppImage ]]; then
  chmod +x "$FILE"
  ln -sf "$FILE" "$HOME/.local/bin/avm"
  "$FILE" >/dev/null 2>&1 &
elif [[ "$FILE" == *.deb ]]; then
  sudo apt install -y "$FILE"
  command -v avm >/dev/null && avm >/dev/null 2>&1 &
fi
