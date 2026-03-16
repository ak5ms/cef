#!/usr/bin/env bash
set -euo pipefail

# Install Python client library.
python -m pip install --upgrade pip
python -m pip install ib_insync

# Download IB Gateway installer for Linux x64.
IBG_URL="https://download2.interactivebrokers.com/installers/ibgateway/latest-standalone/ibgateway-latest-standalone-linux-x64.sh"
OUT="tools/ibgateway-latest-standalone-linux-x64.sh"
curl -fL "$IBG_URL" -o "$OUT"
chmod +x "$OUT"

echo "Installed ib_insync and downloaded IB Gateway installer to $OUT"
