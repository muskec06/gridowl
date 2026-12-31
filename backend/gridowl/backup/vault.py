# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""An encrypted file that is written and read as a stream.

The text is cut into chunks, each sealed with AES-256-GCM. The nonce counts the chunks and marks
the last one, so a chunk that is changed, moved, missing or cut off at the end is found. The key
comes from GRIDOWL_SECRET_KEY and a salt that is new in every file."""

import os
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAGIC = b"gridowl-backup-1\n"
SALT = 16
CHUNK = 1 << 20
TAG = 16


class DamagedError(Exception):
    """Not a backup, changed, not complete, or sealed with another key."""


def _cipher(secret_key: str, salt: bytes) -> AESGCM:
    if not secret_key:
        raise DamagedError("GRIDOWL_SECRET_KEY is not set")
    derived = HKDF(SHA256(), 32, salt, b"gridowl backup").derive(secret_key.encode())
    return AESGCM(derived)


def _nonce(number: int, last: bool) -> bytes:
    return number.to_bytes(11) + bytes([last])


class Sealer:
    """Takes plain bytes, writes sealed ones. Nothing is readable until `close`."""

    def __init__(self, file: BinaryIO, secret_key: str) -> None:
        salt = os.urandom(SALT)
        self._cipher = _cipher(secret_key, salt)
        self._file = file
        self._rest = bytearray()
        self._number = 0
        file.write(MAGIC + salt)

    def write(self, data: bytes) -> int:
        self._rest += data
        while len(self._rest) > CHUNK:  # the last chunk waits for `close`
            self._seal(bytes(self._rest[:CHUNK]), last=False)
            del self._rest[:CHUNK]
        return len(data)

    def close(self) -> None:
        self._seal(bytes(self._rest), last=True)
        self._rest.clear()

    def _seal(self, chunk: bytes, last: bool) -> None:
        self._file.write(self._cipher.encrypt(_nonce(self._number, last), chunk, MAGIC))
        self._number += 1


class Opener:
    """Reads what a Sealer wrote."""

    def __init__(self, file: BinaryIO, secret_key: str) -> None:
        if file.read(len(MAGIC)) != MAGIC:
            raise DamagedError("this is not a backup of gridowl")
        self._cipher = _cipher(secret_key, file.read(SALT))
        self._file = file
        self._next = file.read(CHUNK + TAG)
        self._rest = bytearray()
        self._number = 0
        self._ended = False

    def read(self, size: int = -1) -> bytes:
        while not self._ended and (size < 0 or len(self._rest) < size):
            self._open()
        size = len(self._rest) if size < 0 else size
        found = bytes(self._rest[:size])
        del self._rest[:size]
        return found

    def _open(self) -> None:
        sealed, self._next = self._next, self._file.read(CHUNK + TAG)
        last = not self._next
        try:
            self._rest += self._cipher.decrypt(_nonce(self._number, last), sealed, MAGIC)
        except InvalidTag:
            text = "the backup is damaged, not complete, or made with another GRIDOWL_SECRET_KEY"
            raise DamagedError(text) from None
        self._number += 1
        self._ended = last
