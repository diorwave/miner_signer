#!/usr/bin/env bash
#
# Build `connito-signer` — a single-file Linux executable that signs a dashboard
# login challenge with your btcli hotkey. Bundles all Python deps (incl. the sr25519
# bindings) into one file; runs with the system python3. No root needed.
#
# IMPORTANT: native extensions are tied to the Python version, so build this on (or for)
# a machine with the SAME python3 minor version you'll run it on. This script builds for
# THIS machine's python3, so running it on the target box is the safe bet.
#
# Usage:
#   ./build_linux.sh
#   ./connito-signer <wallet> <hotkey> "<nonce>"
#
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/cli"

echo "[build] python: $(python3 --version 2>&1)"

if command -v uv >/dev/null 2>&1; then
  # Pin the build venv to the SAME python3 the exe will run with, so the bundled
  # native wheels (sr25519, xxhash, …) match the runtime ABI.
  uv venv --seed --python "$(command -v python3)" .buildenv >/dev/null 2>&1
  .buildenv/bin/pip install -q shiv
  BUILD=".buildenv/bin/shiv"
elif python3 -m pip --version >/dev/null 2>&1; then
  python3 -m pip install --user -q shiv
  BUILD="python3 -m shiv"
else
  echo "[build] need uv or pip. install one — or skip the build and just run" >&2
  echo "        apps/api/scripts/sign_challenge.py (works wherever btcli is installed)." >&2
  exit 1
fi

$BUILD . -c connito-signer -o "$HERE/connito-signer" -p '/usr/bin/env python3'
chmod +x "$HERE/connito-signer"

echo
echo "[build] done: $HERE/connito-signer"
echo "[build] usage: $HERE/connito-signer <wallet> <hotkey> \"<nonce>\""
