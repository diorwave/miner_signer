#!/usr/bin/env python3
"""Connito Login Signer (CLI) — sign a dashboard login challenge with a btcli hotkey.

Headless-friendly. Reads the hotkey from ~/.bittensor/wallets (or $BT_WALLET_PATH) and
signs the nonce with sr25519 over nonce.encode("utf-8") — exactly what the backend
verifies. The private key stays on this machine; only the signature is printed.

This is the LOGIN key (proves who you are), NOT the SSH key that controls the miner.
"""

from __future__ import annotations

import glob
import json
import os
import sys


def _wallet_root() -> str:
    root = os.environ.get("BT_WALLET_PATH") or os.path.join(
        os.path.expanduser("~"), ".bittensor", "wallets"
    )
    return root


def find_hotkey_file(wallet: str, hotkey: str) -> str | None:
    root = _wallet_root()
    direct = os.path.join(root, wallet, "hotkeys", hotkey)
    if os.path.isfile(direct):
        return direct
    targets = {wallet, hotkey}  # either arg may be an ss58 address
    for path in glob.glob(os.path.join(root, "*", "hotkeys", "*")):
        try:
            with open(path) as f:
                data = json.load(f)
        except Exception:
            continue
        if data.get("ss58Address") in targets:
            return path
    return None


def _load_keypair():
    try:
        from substrateinterface import Keypair
    except ImportError:
        try:
            from bittensor_wallet import Keypair  # type: ignore
        except ImportError as exc:
            raise RuntimeError("no sr25519 lib found (install substrate-interface)") from exc
    return Keypair


def _keypair_from_secret(secret: str):
    """Build a keypair from a pasted mnemonic or 0x seed."""
    Keypair = _load_keypair()
    secret = secret.strip()
    is_seed = secret.startswith("0x") and len(secret) in (66, 130)
    return Keypair.create_from_seed(secret) if is_seed else Keypair.create_from_mnemonic(secret)


def _keypair_from_file(data: dict):
    """Build a keypair from a btcli hotkey file dict.

    Mnemonic-created keys carry secretPhrase/secretSeed; keys created from a --uri
    (e.g. //Alice) instead carry a raw privateKey. Handle all three.
    """
    Keypair = _load_keypair()
    if data.get("secretPhrase"):
        return Keypair.create_from_mnemonic(data["secretPhrase"])
    if data.get("secretSeed"):
        return Keypair.create_from_seed(data["secretSeed"])
    return Keypair.create_from_private_key(
        data["privateKey"],
        ss58_address=data.get("ss58Address"),
        crypto_type=data.get("cryptoType", 1),
    )


def main() -> int:
    if len(sys.argv) != 4 or not sys.argv[3].strip():
        print('usage: connito-signer <wallet> <hotkey> "<nonce>"', file=sys.stderr)
        print("  <wallet>/<hotkey> may be btcli names (see `btcli wallet list`) or ss58.",
              file=sys.stderr)
        return 2

    wallet, hotkey, nonce = sys.argv[1], sys.argv[2], sys.argv[3]

    path = find_hotkey_file(wallet, hotkey)
    if not path:
        print(
            f"no hotkey under {_wallet_root()} matching {wallet!r}/{hotkey!r}.\n"
            "tip: `btcli wallet list`, or pass the hotkey ss58 address.",
            file=sys.stderr,
        )
        return 4

    with open(path) as f:
        data = json.load(f)
    if not (data.get("secretPhrase") or data.get("secretSeed") or data.get("privateKey")):
        print(f"{path} has no secretPhrase/secretSeed/privateKey (encrypted?)", file=sys.stderr)
        return 5

    try:
        keypair = _keypair_from_file(data)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 3

    signature = keypair.sign(nonce.encode("utf-8"))
    print(f"hotkey:    {keypair.ss58_address}", file=sys.stderr)
    print("0x" + signature.hex())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
