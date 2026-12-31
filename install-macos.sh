#!/usr/bin/env bash
set -euo pipefail
API="https://api.github.com/repos/git123hub496/WM-Web-Machine-/releases/latest"
URL="$(curl -fsSL "$API" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(next((a["browser_download_url"] for a in d.get("assets",[]) if a["name"].lower().endswith(".dmg")), ""))')"
[[ -n "$URL" ]] || { echo "No AVM .dmg release found yet. A v* release tag must be built first."; exit 1; }
TMP="$(mktemp -d)"
curl -fL "$URL" -o "$TMP/AVM.dmg"
hdiutil attach "$TMP/AVM.dmg"
echo "Drag AVM into Applications, then launch it from Applications."
