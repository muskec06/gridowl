# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The balancing market service for schedules (KGÜP, SOAP) and availability (EAK, REST).

Methods, codes, windows and rules follow the guide as docs/integrations/tpys-dgp.md has it; the
XML around them, the words of an answer and its error codes are assumed there too.
"""

import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel

from gridowl.connectors import tpys_xml
from gridowl.connectors.base import Instruction, Participant, ParticipantRole, Regulation
from gridowl.core.time import MARKET_TZ, day_start, utc_now
from sim.demo.generation import HYDRO, SOLAR
from sim.demo.market import market
from sim.transparency.app import BALANCING_DELAY, CORRECTED_AFTER

Clock = Callable[[], datetime]
Name = Annotated[str | None, Header()]
USER, PASSWORD = "demo", "demo"  # simulator only
UNITS = {"DEMO-UNIT-1": 1, "DEMO-HYDRO-1": 2, "DEMO-SOLAR-1": 3}
CAPACITY = {2: HYDRO.capacity_kw, 3: SOLAR.capacity_kw}
DAY = timedelta(days=1)
# local, the day before delivery
EAK_OPENS, KGUP_OPENS = timedelta(hours=9), timedelta(hours=14)
CLOSES = timedelta(hours=15, minutes=30)
Hours = tuple[Decimal, ...]


class EakDetail(BaseModel):
    saat: int
    miktar: Decimal
    kaynakYetersizligi: Decimal
    iklim: Decimal
    icTuketim: Decimal
    mucbir: Decimal
    dissal: Decimal
    guvenlik: Decimal


class Eak(BaseModel):
    uevcbId: int
    gecerlilikDt: date
    eakDetays: list[EakDetail]
    aciklama: str | None = None


class Refused(Exception):
    """A rule says no."""

    def __init__(self, code: str, cause: str) -> None:
        super().__init__(cause)
        self.code = code


class TpysSimulator:
    """`app` answers the clients. For the next write a test can ask for trouble: it arrives but the
    answer gets lost, or neither arrives."""

    def __init__(self, clock: Clock = utc_now) -> None:
        self._clock = clock
        self.kgup: dict[date, dict[str, Hours]] = {}
        self.eak: dict[date, dict[str, Hours]] = {}
        self.capacity = {number: Decimal(str(kw)) / 1000 for number, kw in CAPACITY.items()}  # MW
        self.instructions: dict[date, list[Instruction]] = {}  # in place of the usual ones
        self.smf_slip = 0.0  # added to the first hour of a day
        self.lose_next_answer = self.drop_next_message = False
        self.app = self._make_app()

    def _require_open(self, day: date, opens: timedelta) -> None:
        before = day_start(day - DAY)
        if not before + opens <= self._clock() < before + CLOSES:
            raise Refused("SIM-1", "Bildirim zamanı dışında")

    def _arrives(self) -> None:
        if self.drop_next_message:
            self.drop_next_message = False
            raise HTTPException(504)

    def _answers(self) -> None:
        if self.lose_next_answer:
            self.lose_next_answer = False
            raise HTTPException(502)

    def _set_kgup(self, document: ET.Element) -> None:
        fields = {tpys_xml.local(field): field.get("v") for field in document}
        if (fields.get("DocumentType"), fields.get("ProcessType")) != ("A14", "A01"):
            raise Refused("SIM-2", "Belge tipi geçerli değil")
        day = date.fromisoformat((fields.get("ResourceScheduleTimeInterval") or "")[:10])
        self._require_open(day, KGUP_OPENS)
        units = tpys_xml.read_schedules(document, day)
        if not units or not units.keys() <= UNITS.keys():
            raise Refused("SIM-3", "UEVÇB bulunamadı")
        _check_quarters(document)
        most = self.eak.get(day, {})
        for code, hours in units.items():
            limit = most.get(code)
            if limit and any(value > top for value, top in zip(hours, limit, strict=True)):
                raise Refused("SIM-4", "KGÜP, EAK değerini aşamaz")
        self.kgup.setdefault(day, {}).update(units)

    def _require_update(self, row: Eak, hours: Hours, code: str) -> None:
        """After the window: a stored EAK, an explanation, and only hours that have not begun."""
        begins, now = day_start(row.gecerlilikDt), self._clock()
        if not begins - DAY + CLOSES <= now < day_start(row.gecerlilikDt + DAY):
            raise Refused("SIM-1", "Bildirim zamanı dışında")
        if not (row.aciklama or "").strip():
            raise Refused("SIM-8", "Açıklama girilmelidir")
        stored = self.eak.get(row.gecerlilikDt, {}).get(code)
        if stored is None:
            raise Refused("SIM-9", "Güncellenecek EAK bulunamadı")
        for hour, (old, new) in enumerate(zip(stored, hours, strict=True)):
            if old != new and begins + timedelta(hours=hour) <= now:
                raise Refused("SIM-10", "Başlamış saat değiştirilemez")

    def _set_eak(self, rows: list[Eak], *, update: bool) -> None:
        codes = {number: code for code, number in UNITS.items()}
        for row in rows:
            if not update:
                self._require_open(row.gecerlilikDt, EAK_OPENS)
            if row.uevcbId not in codes:
                raise Refused("SIM-3", "UEVÇB bulunamadı")
            if [detail.saat for detail in row.eakDetays] != list(range(24)):
                raise Refused("SIM-5", "24 saat bildirilmelidir")
            for detail in row.eakDetays:
                lacking = sum(value for name, value in detail if name not in ("saat", "miktar"))
                if detail.miktar < 0 or detail.miktar + lacking != self.capacity.get(row.uevcbId):
                    raise Refused("SIM-6", "Eksik gücün nedeni belirtilmelidir")
            if update:
                hours = tuple(detail.miktar for detail in row.eakDetays)
                self._require_update(row, hours, codes[row.uevcbId])
        for row in rows:
            hours = tuple(detail.miktar for detail in row.eakDetays)
            self.eak.setdefault(row.gecerlilikDt, {})[codes[row.uevcbId]] = hours

    def _call(self, method: str, content: ET.Element) -> list[ET.Element]:
        if method == "setDGPKesinGunlukUretimPlan":
            self._arrives()
            try:
                self._set_kgup(content[0])
            except (IndexError, ValueError, tpys_xml.BadXml):
                return _said("ERROR", "SIM-0", "Belge okunamadı")
            except Refused as error:
                return _said("ERROR", error.code, str(error))
            self._answers()
            return _said("SUCCESS")
        if method == "getTalimat":
            return self._instructions(date.fromisoformat(content[0].text or ""))
        if method == "getSmf":
            return self._system_hours(date.fromisoformat(content[0].text or ""))
        stored = {"getKgupOrg": self.kgup, "getEakOrg": self.eak}.get(method)
        if stored is None:
            raise HTTPException(400)
        day = date.fromisoformat(content[0].text or "")
        somebody = Participant("DEMO", ParticipantRole.GENERATOR)
        return [tpys_xml.schedule_document(day, somebody, stored.get(day, {}), self._clock())]

    def _instructions(self, day: date) -> list[ET.Element]:
        """The river plant is asked for more in the evening and for less at night, on most days."""
        words = {way: word for word, way in tpys_xml.REGULATIONS.items()}
        rows = self.instructions.get(day)
        if rows is None:
            rows = _usual(day) if day.toordinal() % 3 else []
        return [
            _fields(
                "talimat",
                talimatNo=row.number,
                uevcb=row.unit_code,
                tip=words[row.regulation],
                baslangic=f"{row.start.astimezone(MARKET_TZ):%Y-%m-%dT%H:%M}",
                bitis=f"{row.end.astimezone(MARKET_TZ):%Y-%m-%dT%H:%M}",
                miktar=str(row.megawatts),
            )
            for row in rows
            if row.start - timedelta(minutes=15) <= self._clock()
        ]

    def _system_hours(self, day: date) -> list[ET.Element]:
        """The same prices as the Transparency platform, which has them at the same time."""
        states = {-1: "1", 0: "2", 1: "3"}
        start, now = day_start(day), self._clock()
        found: list[ET.Element] = []
        for hour, row in enumerate(market(start, start + DAY).itertuples(index=False)):
            out_at = start + timedelta(hours=hour + 1) + BALANCING_DELAY
            if out_at > now:
                break
            values: Any = row
            price = values.smf if out_at + CORRECTED_AFTER <= now else values.first_smf
            price = float(price) + (0.0 if hour else self.smf_slip)
            state = states[int(values.direction)]
            found.append(_fields("smf", saat=str(hour), fiyat=repr(price), durum=state))
        return found

    def _make_app(self) -> FastAPI:
        app = FastAPI()

        def enter(username: Name, password: Name) -> None:
            if (username, password) != (USER, PASSWORD):
                raise HTTPException(401)

        @app.post("/dgp")
        async def soap(  # pyright: ignore[reportUnusedFunction]
            request: Request, username: Name = None, password: Name = None
        ) -> Response:
            enter(username, password)
            content = tpys_xml.content(await request.body())
            method = tpys_xml.local(content)
            answer = tpys_xml.request(f"{method}Response", *self._call(method, content))
            return Response(answer, media_type="text/xml")

        @app.post("/dgprest/DgpServiceRest/setEak")
        @app.post("/dgprest/DgpServiceRest/setGerekceliEak")
        def set_eak(  # pyright: ignore[reportUnusedFunction]
            request: Request, rows: list[Eak], username: Name = None, password: Name = None
        ) -> dict[str, Any]:
            enter(username, password)
            self._arrives()
            try:
                self._set_eak(rows, update=request.url.path.endswith("/setGerekceliEak"))
            except Refused as error:
                return {"status": "ERROR", "errorCode": error.code, "cause": str(error)}
            self._answers()
            return {"status": "SUCCESS", "errorCode": None, "cause": None}

        return app


def _fields(name: str, **values: str) -> ET.Element:
    element = ET.Element(name)
    for field, text in values.items():
        ET.SubElement(element, field).text = text
    return element


def _usual(day: date) -> list[Instruction]:
    def at(hour: int, minute: int) -> datetime:
        return day_start(day) + timedelta(hours=hour, minutes=minute)

    number, unit = f"{day:%Y%m%d}", "DEMO-HYDRO-1"
    down, up = Regulation.DOWN, Regulation.UP
    return [
        Instruction(f"{number}-1", unit, down, at(3, 0), at(4, 30), Decimal("1.0")),
        Instruction(f"{number}-2", unit, up, at(19, 20), at(20, 45), Decimal("1.5")),
    ]


def _said(status: str, code: str = "", cause: str = "") -> list[ET.Element]:
    fields: list[ET.Element] = []
    for name, text in (("status", status), ("errorCode", code), ("cause", cause)):
        fields.append(ET.Element(name))
        fields[-1].text = text
    return fields


def _check_quarters(document: ET.Element) -> None:
    """Four quarter hours where the power rises by more than 200 MW, and only there."""
    for series in document:
        periods = [child for child in series if tpys_xml.local(child) == "Period"]
        before: Decimal | None = None
        for period in periods:
            quantities = [
                Decimal(field.get("v") or "0")
                for field in period.iter()
                if tpys_xml.local(field) == "Qty"
            ]
            mean = sum(quantities, Decimal(0)) / len(quantities)
            rises = before is not None and mean - before > tpys_xml.JUMP
            if len(quantities) != (4 if rises else 1):
                raise Refused("SIM-7", "Çeyrek saatlik değerler beklenen yerde değil")
            before = mean
