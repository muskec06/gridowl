# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Tells whether a thread that should come round again and again still does."""

import time


class Heartbeat:
    def __init__(self, limit_seconds: float) -> None:
        self._limit = limit_seconds
        self._last: float | None = None

    def beat(self) -> None:
        self._last = time.monotonic()

    def alive(self) -> bool:
        return self._last is not None and time.monotonic() - self._last < self._limit
