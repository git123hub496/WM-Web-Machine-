#!/usr/bin/env bash
set -euo pipefail
if ! command -v brew >/dev/null; then echo "Install Homebrew first: https://brew.sh"; exit 1; fi
brew install qemu
echo "QEMU installed. Apple HVF is used when supported. Guest architecture must match your Mac's capabilities."