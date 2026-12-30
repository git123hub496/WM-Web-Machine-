#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required. On Chromebook, enable the Linux development environment first."
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --disable-pip-version-check -r requirements.txt

URL="http://127.0.0.1:8765"
echo "Starting WM Web Machine at $URL"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT

for _ in {1..30}; do
  if python -c "import urllib.request; urllib.request.urlopen('$URL', timeout=1)" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

python -c "import webbrowser; webbrowser.open('$URL')" || true
echo "If the browser did not open, visit $URL"
wait "$SERVER_PID"
