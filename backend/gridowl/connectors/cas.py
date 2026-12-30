# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Sign-in to EPİAŞ (docs/integrations/epias-cas.md).

A TGT stands for the signed-in user and is kept; a service ticket (ST) is good for one request.
Both open the account as the password does: they never go into a message or a log.
"""

import time
from collections.abc import Callable
from hashlib import sha256
from threading import Lock

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import ConnectorError
from gridowl.connectors.http import Sleep, send

_KEEP = 115 * 60.0  # seconds; a TGT is valid for two hours
_HEADERS = {"Accept": "text/plain"}


class TicketStore:
    """TGTs of this process, so that not every request and job signs in again."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = Lock()
        self._kept: dict[str, tuple[str, float]] = {}

    def get(self, key: str) -> str | None:
        with self._lock:
            ticket, until = self._kept.get(key, ("", 0.0))
            return ticket if ticket and self._clock() < until else None

    def put(self, key: str, ticket: str) -> None:
        with self._lock:
            now = self._clock()
            self._kept = {k: kept for k, kept in self._kept.items() if kept[1] > now}
            self._kept[key] = (ticket, now + _KEEP)

    def drop(self, key: str, ticket: str) -> None:
        """Only this ticket: another thread may have a newer one already."""
        with self._lock:
            if self._kept.get(key, ("", 0.0))[0] == ticket:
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
