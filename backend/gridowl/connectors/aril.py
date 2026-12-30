# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of the Aril OSOS customer portal (docs/integrations/aril-osos.md)."""

import time
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from typing import Any

import httpx2

from gridowl.connectors import base
from gridowl.connectors.base import ConnectorError, MeterReading, ReadingQuality, RemoteMeter
from gridowl.core.time import MARKET_TZ, to_utc

_API = "/aril-portalserver/customer-rest-api"
_TIME = "%Y%m%d%H%M%S"
_PLANT = 15
_PAGE = 100
_WAITS = (1.0, 4.0)  # seconds before the second and the third try


def _local(moment: datetime) -> str:
    return to_utc(moment).astimezone(MARKET_TZ).strftime(_TIME)


def _parse_time(value: object) -> datetime:
    return to_utc(datetime.strptime(str(value), _TIME).replace(tzinfo=MARKET_TZ))


def _months(start: datetime, end: datetime) -> Iterator[tuple[datetime, datetime]]:
    """Split a range at local month starts, so that no answer gets too large."""
    while start < end:
        local = start.astimezone(MARKET_TZ)
        first = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        following = (first + timedelta(days=32)).replace(day=1)
        stop = min(end, to_utc(following))
        yield start, stop
        start = stop


class ArilClient:
    """`MeterSource` over one portal account."""

    def __init__(
        self,
        base_url: str,
        user_name: str,
        password: str,
        http: httpx2.Client,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = base_url.rstrip("/") + _API
        self._credentials = {"UserCode": user_name, "Password": password}
        self._http = http
        self._sleep = sleep
        self._token: str | None = None
        self._owner_types: dict[str, int] = {}

    def _send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        """One request; time-outs and server errors are tried again."""
        for wait in (*_WAITS, None):
            try:
                response = self._http.request(method, self._url + path, **options)
            except httpx2.TransportError:
                pass
            else:
                if response.status_code < 500:
                    return response
            if wait is not None:
                self._sleep(wait)
        raise ConnectorError(base.UNREACHABLE, "the portal does not answer")

    def _login(self) -> str:
        response = self._send("PUT", "/generate-token", json=self._credentials)
        if response.status_code == 400:
            raise ConnectorError(base.LOGIN_REFUSED, "the portal refused the login")
        if response.status_code != 201:
            raise ConnectorError(base.BAD_ANSWER, f"token: status {response.status_code}")
        # the guide does not say whether the token is a JSON string or plain text
        return response.text.strip().strip('"')

    def _call(self, service: str, body: dict[str, Any]) -> list[dict[str, Any]]:
        fresh = self._token is None
        if self._token is None:
            self._token = self._login()
        response = self._send(
            "POST", f"/proxy-aril/{service}", json=body, headers={"aril-service-token": self._token}
        )
        if response.status_code == 401 and not fresh:
            self._token = None
            return self._call(service, body)
        if response.status_code == 401:
            raise ConnectorError(base.LOGIN_REFUSED, "the portal refused a new token")
        if response.status_code != 200:
            raise ConnectorError(base.REFUSED, f"{service}: status {response.status_code}")
        try:
            rows = response.json()["ResultList"]
            if not isinstance(rows, list):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            raise ConnectorError(base.BAD_ANSWER, f"{service}: unexpected answer") from None
        return rows  # pyright: ignore[reportUnknownVariableType]

    def meters(self) -> list[RemoteMeter]:
        found: list[RemoteMeter] = []
        page = 1
        while True:
            rows = self._call(
                "GetCustomerPortalSubscriptions", {"PageNumber": page, "PageSize": _PAGE}
            )
            try:
                for row in rows:
                    external_id = str(row["SubscriptionSerno"])
                    self._owner_types[external_id] = int(row["DefinitionType"])
                    last = row.get("LastProfileDate")
                    found.append(
                        RemoteMeter(
                            external_id=external_id,
                            title=str(row.get("Title") or ""),
                            serial=str(row.get("MeterSerial") or ""),
                            is_plant=int(row["DefinitionType"]) == _PLANT,
                            last_reading_at=_parse_time(last) if last else None,
                        )
                    )
            except (KeyError, ValueError, TypeError):
                raise ConnectorError(base.BAD_ANSWER, "subscription row") from None
            if len(rows) < _PAGE:
                return found
            page += 1

    def readings(self, external_id: str, start: datetime, end: datetime) -> list[MeterReading]:
        if external_id not in self._owner_types:
            self.meters()
        if external_id not in self._owner_types:
            raise ConnectorError(base.REFUSED, "the portal user cannot see this meter")
        found: list[MeterReading] = []
        for first, stop in _months(start, end):
            rows = self._call(
                "GetOwnerConsumptions",
                {
                    "OwnerSerno": int(external_id),
                    "StartDate": _local(first),
                    "EndDate": _local(stop),
                    "IncludeLoadProfiles": False,
                    "OwnerType": self._owner_types[external_id],
                    "WithoutMultiplier": False,
                    "MergeResult": True,
                },
            )
            try:
                readings = [_reading(row) for row in rows]
            except (KeyError, ValueError, TypeError):
                raise ConnectorError(base.BAD_ANSWER, "consumption row") from None
            found.extend(r for r in readings if first <= r.start < stop)
        return found


def _reading(row: dict[str, Any]) -> MeterReading:
    """kWh → MWh. A status or an added amount means the company estimated the hour."""
    estimated = any(float(row.get(key) or 0) != 0 for key in ("St", "Addcn", "Addgn"))
    return MeterReading(
        start=_parse_time(row["Pd"]),
        consumption_mwh=round(float(row["Cn"] or 0) / 1000, 9),
        generation_mwh=round(float(row["Gn"] or 0) / 1000, 9),
        quality=ReadingQuality.ESTIMATED if estimated else ReadingQuality.MEASURED,
    )
