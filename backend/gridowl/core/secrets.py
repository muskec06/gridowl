# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Encryption of stored passwords. `python -m gridowl.core.secrets` prints a new key."""

from cryptography.fernet import Fernet, InvalidToken

from gridowl.core.errors import Problem
from gridowl.settings import Settings


def _cipher(settings: Settings) -> Fernet:
    try:
        return Fernet(settings.secret_key)
    except ValueError:
        raise Problem("no_secret_key", "GRIDOWL_SECRET_KEY is not set or not valid") from None


def encrypt(settings: Settings, text: str) -> str:
    return _cipher(settings).encrypt(text.encode()).decode()


def decrypt(settings: Settings, token: str) -> str:
    try:
        return _cipher(settings).decrypt(token).decode()
    except InvalidToken:
        raise Problem("wrong_secret_key", "stored with another GRIDOWL_SECRET_KEY") from None


if __name__ == "__main__":
    print(Fernet.generate_key().decode())
