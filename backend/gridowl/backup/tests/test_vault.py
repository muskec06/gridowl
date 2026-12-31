# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
from io import BytesIO

import pytest

from gridowl.backup import vault
from gridowl.backup.vault import DamagedError, Opener, Sealer


def _sealed(data: bytes, monkeypatch: pytest.MonkeyPatch) -> bytes:
    monkeypatch.setattr(vault, "CHUNK", 10)
    out = BytesIO()
    sealer = Sealer(out, "key")
    for start in range(0, len(data), 7):
        sealer.write(data[start : start + 7])
    sealer.close()
    return out.getvalue()


@pytest.mark.parametrize("size", [0, 1, 9, 10, 11, 20, 35])
def test_what_goes_in_comes_out(size: int, monkeypatch: pytest.MonkeyPatch) -> None:
    data = bytes(range(size))
    sealed = _sealed(data, monkeypatch)
    assert Opener(BytesIO(sealed), "key").read() == data
    opener = Opener(BytesIO(sealed), "key")
    assert b"".join(iter(lambda: opener.read(3), b"")) == data


def test_the_same_content_is_never_the_same_file(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _sealed(b"meter", monkeypatch) != _sealed(b"meter", monkeypatch)
    assert b"meter" not in _sealed(b"meter", monkeypatch)


def test_damage_is_found(monkeypatch: pytest.MonkeyPatch) -> None:
    sealed = _sealed(bytes(25), monkeypatch)
    begin, chunk = len(vault.MAGIC) + vault.SALT, 10 + vault.TAG
    first, second = sealed[begin : begin + chunk], sealed[begin + chunk : begin + 2 * chunk]
    rest = sealed[begin + 2 * chunk :]
    for wrong in (
        sealed[:-1],  # cut
        sealed[: begin + 2 * chunk],  # cut between two chunks
        sealed[:begin] + second + first + rest,  # moved
        sealed[:begin] + second + rest,  # one is missing
        sealed[:-20] + bytes([sealed[-20] ^ 1]) + sealed[-19:],  # changed
    ):
        with pytest.raises(DamagedError):
            Opener(BytesIO(wrong), "key").read()
    with pytest.raises(DamagedError):
        Opener(BytesIO(sealed), "other").read()
    with pytest.raises(DamagedError, match="not a backup"):
        Opener(BytesIO(b"something else"), "key")
