# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""How every connector sends a request."""

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx2

from gridowl.connectors.base import UNREACHABLE, ConnectorError

# the library writes every address into the log, and some hold a ticket or a user's key
for _name in ("httpx2", "httpcore2"):
    logging.getLogger(_name).setLevel(logging.WARNING)

Sleep = Callable[[float], None]
WAITS = (1.0, 4.0)  # seconds before the second and the third try


def send(
    http: httpx2.Client, method: str, url: str, sleep: Sleep = time.sleep, **options: Any
) -> httpx2.Response:
    """One request; time-outs and server errors are tried again. Only for calls that may repeat."""
    for wait in (*WAITS, None):
        try:
            response = http.request(method, url, **options)
        except httpx2.TransportError:
            pass
        else:
            if response.status_code < 500:
                return response
        if wait is not None:
            sleep(wait)
    raise ConnectorError(UNREACHABLE, "the system does not answer")
