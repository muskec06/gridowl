# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Sign-in to EPİAŞ (docs/integrations/epias-cas.md).

A TGT stands for the signed-in user and is kept; a service ticket (ST) is good for one request.
Both open the account as the password does: they never go into a message or a log.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from threading import Lock
from typing import Any

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import ConnectorError
from gridowl.connectors.http import Sleep, send

# seconds; at the market services a TGT ends 45 minutes after its last use, at the Transparency
# platform two hours after it was made
_IDLE, _KEEP = 40 * 60.0, 115 * 60.0
_NEEDS_LOGIN = (301, 302, 401)  # the guide speaks of a redirect without a ticket
_HEADERS = {"Accept": "text/plain"}


@dataclass
class _Kept:
    ticket: str
    made: float
    used: float


class TicketStore:
    """TGTs of this process. CAS blocks a user who makes a new one for every request."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = Lock()
        self._kept: dict[str, _Kept] = {}

    def _alive(self, kept: _Kept) -> bool:
        now = self._clock()
        return now < kept.used + _IDLE and now < kept.made + _KEEP

    def get(self, key: str) -> str | None:
        with self._lock:
            kept = self._kept.get(key)
            if kept is None or not self._alive(kept):
                return None
            kept.used = self._clock()
            return kept.ticket

    def put(self, key: str, ticket: str) -> None:
        with self._lock:
            now = self._clock()
            self._kept = {k: kept for k, kept in self._kept.items() if self._alive(kept)}
            self._kept[key] = _Kept(ticket, now, now)

    def drop(self, key: str, ticket: str) -> None:
        """Only this ticket: another thread may have a newer one already."""
        with self._lock:
            kept = self._kept.get(key)
            if kept and kept.ticket == ticket:
                del self._kept[key]


class CasClient:
    """One user of one CAS address."""

    def __init__(
        self,
        url: str,
        user: str,
        password: str,
        http: httpx2.Client,
        store: TicketStore | None = None,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._url = url.rstrip("/")  # CAS refuses an address that ends with a slash
        self._credentials = {"username": user, "password": password}
        self._http = http
        self._store = store or TicketStore()
        self._sleep = sleep
        # with the password in it, a changed or wrong password never finds an old ticket
        self._key = sha256("\0".join((self._url, user, password)).encode()).hexdigest()

    def _post(self, url: str, data: dict[str, str]) -> httpx2.Response:
        return send(self._http, "POST", url, self._sleep, data=data, headers=_HEADERS)

    def sign_in(self) -> str:
        """A new TGT, whatever is kept."""
        response = self._post(self._url, self._credentials)
        if response.status_code in (400, 401, 403):
            raise ConnectorError(base.LOGIN_REFUSED, "EPİAŞ refused the login")
        ticket = response.text.strip()
        if response.status_code != 201 or not ticket.startswith("TGT-"):
            raise ConnectorError(base.BAD_ANSWER, f"sign-in: status {response.status_code}")
        self._store.put(self._key, ticket)
        return ticket

    def ticket(self) -> str:
        """The TGT, kept or new."""
        return self._store.get(self._key) or self.sign_in()

    def forget(self, ticket: str) -> None:
        """A service or CAS itself no longer takes this TGT."""
        self._store.drop(self._key, ticket)

    def service_ticket(self, service: str) -> str:
        """An ST for one request to the service."""
        for _ in range(2):
            ticket = self.ticket()
            response = self._post(f"{self._url}/{ticket}", {"service": service})
            if response.status_code == 404:  # the TGT has ended before its time
                self.forget(ticket)
                continue
            answer = response.text.strip()
            if response.status_code != 200 or not answer.startswith("ST-"):
                raise ConnectorError(
                    base.BAD_ANSWER, f"service ticket: status {response.status_code}"
                )
            return answer
        raise ConnectorError(base.LOGIN_REFUSED, "a new ticket was refused")

    def post_json(self, url: str, body: dict[str, Any]) -> httpx2.Response:
        """A request to a service that takes the TGT itself, not a service ticket."""
        for _ in range(2):
            ticket = self.ticket()
            headers = {"TGT": ticket, "Accept": "application/json"}
            response = send(self._http, "POST", url, self._sleep, json=body, headers=headers)
            if response.status_code not in _NEEDS_LOGIN:
                return response
            self.forget(ticket)
        raise ConnectorError(base.LOGIN_REFUSED, "a new ticket was refused")
