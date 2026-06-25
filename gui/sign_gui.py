#!/usr/bin/env python3
"""Connito Login Signer — Linux GUI (PySide6).

Signs a dashboard login challenge with your btcli HOTKEY (sr25519 over
nonce.encode("utf-8")). The private key stays on this machine; only the signature is
shown. This is the LOGIN key, not the SSH key that controls the miner.

PySide6 bundles Qt in its wheel, so no system packages are needed:
    pip install pyside6 substrate-interface
    python sign_gui.py
"""

from __future__ import annotations

import glob
import json
import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


# --- signing core (no Qt) ---------------------------------------------------------

def wallet_root() -> str:
    return os.environ.get("BT_WALLET_PATH") or os.path.join(
        os.path.expanduser("~"), ".bittensor", "wallets"
    )


def find_hotkey_file(wallet: str, hotkey: str) -> str | None:
    root = wallet_root()
    direct = os.path.join(root, wallet, "hotkeys", hotkey)
    if os.path.isfile(direct):
        return direct
    targets = {wallet, hotkey}
    for path in glob.glob(os.path.join(root, "*", "hotkeys", "*")):
        try:
            with open(path) as f:
                if json.load(f).get("ss58Address") in targets:
                    return path
        except Exception:
            continue
    return None


def _load_keypair_cls():
    try:
        from substrateinterface import Keypair

        return Keypair
    except ImportError as primary:
        try:
            from bittensor_wallet import Keypair  # type: ignore

            return Keypair
        except ImportError:
            # Surface the REAL reason substrateinterface failed (usually a native
            # sr25519 wheel built for a different python version), not the fallback.
            raise RuntimeError(
                "Could not load the sr25519 library.\n\n"
                f"substrateinterface import failed: {primary}\n\n"
                "If you're running the single-file binary, your python3 likely differs "
                f"from the one it was built for ({sys.version.split()[0]} is running now). "
                "Rebuild on this machine: tools/signer/build_gui_linux.sh\n"
                "Or run the CLI signer: tools/signer/connito-signer <wallet> <hotkey> \"<nonce>\""
            ) from primary


def keypair_from_secret(secret: str):
    """Build a keypair from a pasted mnemonic or 0x seed."""
    Keypair = _load_keypair_cls()
    secret = secret.strip()
    is_seed = secret.startswith("0x") and len(secret) in (66, 130)
    return Keypair.create_from_seed(secret) if is_seed else Keypair.create_from_mnemonic(secret)


def keypair_from_file(data: dict):
    """Build a keypair from a btcli hotkey file dict.

    Mnemonic-created keys carry secretPhrase/secretSeed; keys created from a --uri
    (e.g. //Alice) instead carry a raw privateKey. Handle all three.
    """
    Keypair = _load_keypair_cls()
    if data.get("secretPhrase"):
        return Keypair.create_from_mnemonic(data["secretPhrase"])
    if data.get("secretSeed"):
        return Keypair.create_from_seed(data["secretSeed"])
    return Keypair.create_from_private_key(
        data["privateKey"],
        ss58_address=data.get("ss58Address"),
        crypto_type=data.get("cryptoType", 1),
    )


def sign_with(kp, nonce: str) -> tuple[str, str]:
    """Return (ss58_address, 0x_signature) for an already-built keypair."""
    sig = "0x" + kp.sign(nonce.encode("utf-8")).hex()
    return kp.ss58_address, sig


# --- GUI --------------------------------------------------------------------------

DARK = """
QWidget { background:#0a0c10; color:#d6dde6; font-size:12px; }
QGroupBox { border:1px solid #1c2430; border-radius:6px; margin-top:10px; padding:8px; }
QGroupBox::title { subcontrol-origin: margin; left:8px; color:#8a96a6; }
QLineEdit, QPlainTextEdit { background:#070a0e; border:1px solid #1c2430; border-radius:4px; padding:5px; }
QPushButton { background:#11202c; border:1px solid #1d6fa5; color:#3fb6ff; border-radius:4px; padding:6px 12px; }
QPushButton:hover { background:#16344a; }
QLabel#hint { color:#56616f; }
QLabel#ok { color:#3ad17e; }
"""


class SignerWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Connito Login Signer")
        self.resize(560, 460)
        self._keyfile: dict | None = None

        root = QVBoxLayout(self)
        root.addWidget(QLabel("Connito SN102 — hotkey login signature"))
        hint = QLabel("Sign the challenge from the dashboard with your hotkey. The key never leaves this machine.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        # 1. Key
        keybox = QGroupBox("1. Your hotkey")
        kl = QVBoxLayout(keybox)
        row = QHBoxLayout()
        load_btn = QPushButton("Load btcli hotkey file…")
        load_btn.clicked.connect(self.on_load)
        row.addWidget(load_btn)
        self.key_status = QLabel("No key loaded")
        self.key_status.setObjectName("ok")
        row.addWidget(self.key_status, 1)
        kl.addLayout(row)
        kl.addWidget(QLabel("…or paste a mnemonic / 0x seed (kept local):"))
        self.mnemonic = QLineEdit()
        self.mnemonic.setEchoMode(QLineEdit.Password)
        kl.addWidget(self.mnemonic)
        root.addWidget(keybox)

        # 2. Nonce
        ncbox = QGroupBox("2. Challenge nonce (from the dashboard)")
        nl = QVBoxLayout(ncbox)
        self.nonce = QLineEdit()
        nl.addWidget(self.nonce)
        root.addWidget(ncbox)

        sign_btn = QPushButton("Sign  →")
        sign_btn.clicked.connect(self.on_sign)
        root.addWidget(sign_btn, 0, Qt.AlignLeft)

        # 3. Output
        outbox = QGroupBox("3. Signature — paste into the dashboard")
        ol = QVBoxLayout(outbox)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setFixedHeight(80)
        ol.addWidget(self.out)
        copy_btn = QPushButton("Copy signature")
        copy_btn.clicked.connect(self.on_copy)
        ol.addWidget(copy_btn, 0, Qt.AlignLeft)
        root.addWidget(outbox)

        self.derived = QLabel("")
        self.derived.setObjectName("hint")
        root.addWidget(self.derived)

    def on_load(self) -> None:
        start = wallet_root() if os.path.isdir(wallet_root()) else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, "Select your btcli hotkey file", start)
        if not path:
            return
        try:
            with open(path) as f:
                data = json.load(f)
            if not (data.get("secretPhrase") or data.get("secretSeed") or data.get("privateKey")):
                raise RuntimeError("No secretPhrase/secretSeed/privateKey in this file (encrypted?).")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Could not load hotkey", str(exc))
            return
        self._keyfile = data
        self.mnemonic.clear()
        self.key_status.setText(f"Loaded: {data.get('ss58Address') or os.path.basename(path)}")

    def on_sign(self) -> None:
        pasted = self.mnemonic.text().strip()
        nonce = self.nonce.text().strip()
        if not pasted and not self._keyfile:
            QMessageBox.warning(self, "Missing key", "Load a hotkey file or paste a mnemonic/seed.")
            return
        if not nonce:
            QMessageBox.warning(self, "Missing nonce", "Paste the challenge nonce from the dashboard.")
            return
        try:
            kp = keypair_from_secret(pasted) if pasted else keypair_from_file(self._keyfile)
            ss58, sig = sign_with(kp, nonce)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Signing failed", str(exc))
            return
        self.out.setPlainText(sig)
        self.derived.setText(f"Signed as hotkey {ss58}")

    def on_copy(self) -> None:
        sig = self.out.toPlainText().strip()
        if sig:
            QApplication.clipboard().setText(sig)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK)
    win = SignerWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
