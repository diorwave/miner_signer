#!/usr/bin/env python3
"""Connito Login Signer — a tiny desktop app to sign a dashboard login challenge.

Runnable as a script (`python sign_tool.py`) or packaged into a single Windows
executable with PyInstaller (see build_windows.bat / README.md).

It signs the challenge nonce with your Bittensor HOTKEY using sr25519 — exactly
nonce.encode("utf-8"), which is what the backend verifies. The private key stays on
this machine; only the signature is produced. This is the LOGIN key, never the SSH key.
"""

from __future__ import annotations

import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def _default_wallet_dir() -> str:
    root = os.environ.get("BT_WALLET_PATH") or os.path.join(
        os.path.expanduser("~"), ".bittensor", "wallets"
    )
    return root if os.path.isdir(root) else os.path.expanduser("~")


def keypair_from_secret(secret: str):
    """Build an sr25519 Keypair from a mnemonic or a 0x seed. Tries substrate-interface
    then bittensor_wallet (ships with btcli)."""
    secret = secret.strip()
    Keypair = None
    try:
        from substrateinterface import Keypair as _K

        Keypair = _K
    except ImportError:
        try:
            from bittensor_wallet import Keypair as _K

            Keypair = _K
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "No sr25519 library found. Install substrate-interface (pip install "
                "substrate-interface) or run where btcli/bittensor_wallet is installed."
            ) from exc

    is_seed = secret.startswith("0x") and len(secret) in (66, 130)
    return Keypair.create_from_seed(secret) if is_seed else Keypair.create_from_mnemonic(secret)


def secret_from_hotkey_file(path: str) -> tuple[str, str | None]:
    """Read a btcli hotkey JSON file; return (secret, ss58Address)."""
    with open(path) as f:
        data = json.load(f)
    secret = data.get("secretPhrase") or data.get("secretSeed")
    if not secret:
        raise RuntimeError("This hotkey file has no secretPhrase/secretSeed (encrypted?).")
    return secret, data.get("ss58Address")


class SignerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Connito Login Signer")
        self.geometry("560x440")
        self.resizable(False, False)
        self._secret: str | None = None  # held in memory only

        pad = {"padx": 10, "pady": 4}

        ttk.Label(self, text="Connito SN102 — hotkey login signature", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", **pad
        )
        ttk.Label(
            self,
            text="Sign the challenge from the dashboard with your hotkey. The key never leaves this machine.",
            wraplength=540,
            foreground="#555",
        ).pack(anchor="w", padx=10)

        # --- Key source ---
        keyframe = ttk.LabelFrame(self, text="1. Your hotkey")
        keyframe.pack(fill="x", padx=10, pady=8)

        self.key_status = tk.StringVar(value="No key loaded")
        ttk.Button(keyframe, text="Load btcli hotkey file…", command=self.on_load_file).pack(
            anchor="w", padx=8, pady=6
        )
        ttk.Label(keyframe, textvariable=self.key_status, foreground="#0a7").pack(anchor="w", padx=8)

        ttk.Label(keyframe, text="…or paste a mnemonic / 0x seed (kept local):").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        self.mnemonic = tk.StringVar()
        ttk.Entry(keyframe, textvariable=self.mnemonic, show="•", width=70).pack(
            anchor="w", padx=8, pady=(0, 8)
        )

        # --- Challenge ---
        chframe = ttk.LabelFrame(self, text="2. Challenge nonce (from the dashboard)")
        chframe.pack(fill="x", padx=10, pady=4)
        self.nonce = tk.StringVar()
        ttk.Entry(chframe, textvariable=self.nonce, width=70).pack(anchor="w", padx=8, pady=8)

        ttk.Button(self, text="Sign  →", command=self.on_sign).pack(anchor="w", padx=10, pady=6)

        # --- Output ---
        outframe = ttk.LabelFrame(self, text="3. Signature — paste into the dashboard")
        outframe.pack(fill="both", expand=True, padx=10, pady=4)
        self.out = tk.Text(outframe, height=4, wrap="char")
        self.out.pack(fill="x", padx=8, pady=8)
        self.out.configure(state="disabled")
        ttk.Button(outframe, text="Copy signature", command=self.on_copy).pack(anchor="w", padx=8, pady=(0, 8))

        self.derived = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.derived, foreground="#555").pack(anchor="w", padx=10)

    # --- actions ---
    def on_load_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select your btcli hotkey file",
            initialdir=_default_wallet_dir(),
        )
        if not path:
            return
        try:
            secret, ss58 = secret_from_hotkey_file(path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Could not load hotkey", str(exc))
            return
        self._secret = secret
        self.mnemonic.set("")
        self.key_status.set(f"Loaded: {ss58 or os.path.basename(path)}")

    def on_sign(self) -> None:
        secret = self.mnemonic.get().strip() or self._secret
        nonce = self.nonce.get().strip()
        if not secret:
            messagebox.showwarning("Missing key", "Load a hotkey file or paste a mnemonic/seed.")
            return
        if not nonce:
            messagebox.showwarning("Missing nonce", "Paste the challenge nonce from the dashboard.")
            return
        try:
            kp = keypair_from_secret(secret)
            sig = "0x" + kp.sign(nonce.encode("utf-8")).hex()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Signing failed", str(exc))
            return
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.insert("1.0", sig)
        self.out.configure(state="disabled")
        self.derived.set(f"Signed as hotkey {kp.ss58_address}")

    def on_copy(self) -> None:
        sig = self.out.get("1.0", "end").strip()
        if sig:
            self.clipboard_clear()
            self.clipboard_append(sig)


if __name__ == "__main__":
    SignerApp().mainloop()
