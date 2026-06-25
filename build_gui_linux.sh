#!/usr/bin/env bash
#
# Build `connito-signer-gui` — a single-file Linux GUI app (PySide6) that signs a
# dashboard login challenge with your btcli hotkey. Qt is bundled in the PySide6
# wheel, so NO `apt install` is needed on the target — just a desktop session.
#
# Big (~280 MB) because it bundles Qt. Native wheels are tied to the Python minor
# version, so build it on (or for) the box you'll run it on — this targets the local
# python3.
#
# Usage:
#   ./build_gui_linux.sh
#   ./connito-signer-gui
#
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/gui"

echo "[build] python: $(python3 --version 2>&1)"

if command -v uv >/dev/null 2>&1; then
  uv venv --seed --python "$(command -v python3)" .guienv >/dev/null 2>&1
  .guienv/bin/pip install -q shiv
  BUILD=".guienv/bin/shiv"
elif python3 -m pip --version >/dev/null 2>&1; then
  python3 -m pip install --user -q shiv
  BUILD="python3 -m shiv"
else
  echo "[build] need uv or pip. Or skip the build:" >&2
  echo "        pip install pyside6 substrate-interface && python3 gui/sign_gui.py" >&2
  exit 1
fi

$BUILD . -c connito-signer-gui -o "$HERE/connito-signer-gui" -p '/usr/bin/env python3'
chmod +x "$HERE/connito-signer-gui"

echo
echo "[build] done: $HERE/connito-signer-gui  (~280MB; Qt bundled, no apt needed)"
echo "[build] run:  $HERE/connito-signer-gui"
