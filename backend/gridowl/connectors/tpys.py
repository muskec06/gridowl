# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Client of TEİAŞ's balancing market service, TPYS (docs/integrations/tpys-dgp.md)."""

import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any, cast

import httpx2

from gridowl.connectors import base, tpys_xml
from gridowl.connectors.base import (
    AvailableHour,
    ConnectorError,
    Instruction,
    Participant,
    Shortfall,
    SystemHour,
    WriteMode,
)
from gridowl.connectors.http import Sleep, send, send_once
from gridowl.core.time import MARKET_TZ, utc_now

REASONS = {
    Shortfall.SOURCE: "kaynakYetersizligi",
    Shortfall.CLIMATE: "iklim",
    Shortfall.OWN_USE: "icTuketim",
    Shortfall.FORCE_MAJEURE: "mucbir",
    Shortfall.EXTERNAL: "dissal",
    Shortfall.SAFETY: "guvenlik",
}


def rest_url(soap_url: str) -> str:
    """The REST service beside a SOAP address, which is all that a connection holds."""
    start, _, name = soap_url.rstrip("/").rpartition("/")
    folder = f"{start}/test" if name == "dgptest" else start
    return f"{folder}/dgprest/DgpServiceRest"


class TpysClient:
    """`ScheduleGateway`. The password goes along with every request, there is no session."""

    def __init__(
        self,
        url: str,
        user: str,
        password: str,
        http: httpx2.Client,
        mode: WriteMode = WriteMode.PREPARE,
        sleep: Sleep = time.sleep,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._url = url.rstrip("/")
        self._headers = {"username": user, "password": password}
        self._http = http
        self._mode = mode
        self._sleep = sleep
        self._clock = clock

    def _post(self, url: str, *, writes: bool, **options: Any) -> httpx2.Response:
        headers = self._headers | options.pop("headers", {})
        if writes:
            response = send_once(self._http, "POST", url, headers=headers, **options)
        else:
            response = send(self._http, "POST", url, self._sleep, headers=headers, **options)
        if response.status_code in (401, 403):
            raise ConnectorError(base.LOGIN_REFUSED, "user name or password were refused")
        if response.status_code >= 300:
            raise ConnectorError(base.REFUSED, f"status {response.status_code}")
        return response

    def _soap(self, method: str, argument: ET.Element, *, writes: bool = False) -> ET.Element:
        headers = {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{method}"'}
        content = tpys_xml.request(method, argument)
        response = self._post(self._url, writes=writes, content=content, headers=headers)
        try:
            answer = tpys_xml.content(response.content)
            if tpys_xml.local(answer) != f"{method}Response":
                raise tpys_xml.BadXml("another answer")
        except tpys_xml.BadXml as error:
            code = base.UNKNOWN_OUTCOME if writes else base.BAD_ANSWER
            raise ConnectorError(code, f"{method}: {error}") from None
        return answer

    def _require_sending(self) -> None:
        if self._mode is WriteMode.PREPARE:
            raise ConnectorError(base.PREPARE_ONLY, "this connection does not send")

    def _read[T](self, method: str, day: date, reader: Callable[[ET.Element], T]) -> T:
        answer = self._soap(method, tpys_xml.day_argument(day))
        try:
            return reader(answer)
        except tpys_xml.BadXml as error:
            raise ConnectorError(base.BAD_ANSWER, f"{method}: {error}") from None

    def _stored(self, method: str, day: date) -> dict[str, tuple[Decimal, ...]]:
        return self._read(method, day, lambda answer: tpys_xml.read_schedules(answer, day))

    def instructions(self, day: date) -> list[Instruction]:
        return self._read("getTalimat", day, tpys_xml.read_instructions)

    def system_hours(self, day: date) -> list[SystemHour]:
        return self._read("getSmf", day, lambda answer: tpys_xml.read_system_hours(answer, day))

    def schedules(self, day: date) -> dict[str, tuple[Decimal, ...]]:
        return self._stored("getKgupOrg", day)

    def availabilities(self, day: date) -> dict[str, tuple[Decimal, ...]]:
        return self._stored("getEakOrg", day)

    def send_schedules(
        self, day: date, sender: Participant, units: Mapping[str, Sequence[Decimal]]
    ) -> None:
        self._require_sending()
        if not units:
            raise ValueError("nothing to send")
        now = self._clock().astimezone(MARKET_TZ)
        document = tpys_xml.schedule_document(day, sender, units, now)
        answer = self._soap("setDGPKesinGunlukUretimPlan", document, writes=True)
        _accepted({tpys_xml.local(field): field.text for field in answer})

    def send_availability(
        self,
        day: date,
        unit_number: int,
        hours: Sequence[AvailableHour],
        explanation: str | None = None,
    ) -> None:
        self._require_sending()
        if len(hours) != tpys_xml.HOURS:
            raise ValueError("an availability has 24 hours")
        details = [
            {"saat": hour, "miktar": float(row.megawatts)}
            | {name: float(row.lacking.get(reason, 0)) for reason, name in REASONS.items()}
            for hour, row in enumerate(hours)
        ]
        row = {"uevcbId": unit_number, "gecerlilikDt": day.isoformat(), "eakDetays": details}
        method = "setEak"
        if explanation is not None:
            method = "setGerekceliEak"
            row["aciklama"] = explanation
        response = self._post(f"{rest_url(self._url)}/{method}", writes=True, json=[row])
        try:
            answer: Any = response.json()
        except ValueError:
            answer = None
        _accepted(answer)


def _accepted(answer: Any) -> None:
    """Reads {status, errorCode, cause}. Whatever else comes back after a write proves nothing."""
    fields = cast(dict[str, Any], answer) if isinstance(answer, dict) else {}
    status = str(fields.get("status") or "").upper()
    if status == "SUCCESS":
        return
    if status == "ERROR":
        said = f"{fields.get('cause') or ''} ({fields.get('errorCode') or '-'})".strip()
        raise ConnectorError(base.REFUSED, said)
    raise ConnectorError(base.UNKNOWN_OUTCOME, "unexpected answer after sending")
