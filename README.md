# Connito Login Signer (desktop app)

A tiny GUI app to produce the **login signature** for the dashboard, for operators whose
hotkey lives on a Windows/desktop machine (no btcli/Python juggling). It signs the
challenge nonce with your hotkey (sr25519 over `nonce.encode()`) — the exact thing the
backend verifies. **The private key never leaves your machine; only the signature is produced.**

This is the LOGIN key (proves who you are). It is NOT the SSH key that controls the miner.

## Linux (Ubuntu) — single-file CLI executable
`build_linux.sh` builds **`connito-signer`**, a single self-contained executable (all
deps bundled, runs with the system `python3`, no root):

```bash
cd apps/api/tools/signer
./build_linux.sh
./connito-signer <wallet> <hotkey> "<nonce>"     # names from `btcli wallet list`, or ss58
# prints your 0x… signature
```

> Native crypto wheels are tied to the Python **minor** version, so build it **on the
> box you'll run it on** (the script targets that machine's `python3`). A prebuilt copy
> for Python 3.12 may already be present as `connito-signer`; if it errors with a missing
> `_xxhash`/binding module, your python differs — just re-run `./build_linux.sh`.

**Zero-build alternative (works on any miner with btcli):** since `btcli` ships
`bittensor_wallet`, you can skip the build entirely and run the plain script —
```bash
python3 apps/api/scripts/sign_challenge.py <wallet> <hotkey> "<nonce>"
```
— it uses the wallet lib already installed on your miner. For a fully OS-portable binary
(no python on target), build with PyInstaller on that box (`sudo apt install binutils`
first): `pip install pyinstaller substrate-interface && pyinstaller --onefile cli/connito_signer.py`.

## Linux GUI (PySide6) — windowed app
A desktop app version. PySide6 bundles Qt in its wheel, so **no `apt install` is
needed** — just a desktop session.

**Run it (no build):**
```bash
pip install pyside6 substrate-interface
python3 apps/api/tools/signer/gui/sign_gui.py
```

**Or build a single-file app:**
```bash
cd apps/api/tools/signer
./build_gui_linux.sh        # → ./connito-signer-gui  (~280 MB; Qt bundled)
./connito-signer-gui
```
In the window: **Load btcli hotkey file…** (or paste a mnemonic/seed) → paste the
**nonce** → **Sign** → **Copy signature** → paste into the dashboard. Same Python-version
caveat as the CLI — build it on the box you'll run it on (the script targets that
machine's `python3`). The 280 MB size is Qt; if you want something tiny, use the CLI
(`connito-signer`, 22 MB) or the plain script.

> The older `sign_tool.py` is a **tkinter** variant (small, but needs
> `sudo apt install python3-tk` on Debian/Ubuntu). The PySide6 app above is preferred on
> Linux because it needs no system packages.

## Build `connito-signer.exe` (on Windows)
Requires Python 3.11+ installed.

```bat
cd apps\api\tools\signer
build_windows.bat
```
Output: **`dist\connito-signer.exe`** — a single-file GUI app (no console window).

> Cross-building a Windows .exe from Linux/macOS isn't supported by PyInstaller — run the
> build on a Windows box. On macOS/Linux the same script builds a native binary:
> `pip install -r requirements.txt && pyinstaller --onefile --windowed --collect-all substrateinterface --name connito-signer sign_tool.py`

## Build without a Windows machine (GitHub Actions)
If you don't have Windows handy, the repo includes
`.github/workflows/build-signer.yml`. Push the repo to GitHub, then either run the
**build-signer** workflow from the Actions tab, or push a tag `signer-v1`. A Windows
runner builds `connito-signer.exe` and uploads it as a downloadable artifact (and a
release asset on the tag). This produces a genuine Windows .exe — no local Windows needed.

## Or just run the script (no build)
```bash
pip install substrate-interface
python sign_tool.py
```

## Use
1. In the dashboard (`/control` → enter hotkey → **Request challenge**), copy the **nonce/message**.
2. Open `connito-signer.exe`. Provide your hotkey one of two ways:
   - **Load btcli hotkey file…** → pick `…\.bittensor\wallets\<wallet>\hotkeys\<hotkey>`, or
   - paste a **mnemonic / 0x seed** (kept in memory only).
3. Paste the **nonce**, click **Sign**, then **Copy signature**.
4. Paste the `0x…` signature into the dashboard → **Verify & sign in**.

## Notes
- The nonce is single-use and expires (~5 min by default). If it lapses, click **Request
  challenge** again and sign the new one.
- Keep the dedicated hotkey on a machine you control; never share your mnemonic/seed.
- If the build fails on the sr25519 binding, ensure the wheels installed
  (`py-sr25519-bindings`, `py-bip39-bindings`) — they ship with `substrate-interface`.
