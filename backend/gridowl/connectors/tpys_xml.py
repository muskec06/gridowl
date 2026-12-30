# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The XML of the balancing market service (TPYS).

The guide gives methods, codes and rules; the exact element names are ASSUMED after ENTSO-E's
planned resource schedule, whose document type A14 it uses (docs/integrations/tpys-dgp.md). They
are written down here and nowhere else. Answers are untrusted input: no document type, so no
entities, and a limit on the size.
"""

import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from gridowl.connectors.base import (
    Instruction,
    Participant,
    ParticipantRole,
    Regulation,
    SystemDirection,
    SystemHour,
)
from gridowl.core.time import MARKET_TZ, day_hours

ENVELOPE = "http://schemas.xmlsoap.org/soap/envelope/"
SERVICE = "http://dgp.tpys.teias.gov.tr/"  # ASSUMED
RECEIVER, DOMAIN = "10X1001A1001A56W", "10YTR-1001A0006O"
ROLES = {
    ParticipantRole.GENERATOR: "A06",
    ParticipantRole.WHOLESALE: "A01",
    ParticipantRole.RETAIL: "A02",
}
OPERATOR_ROLE = "A04"  # ASSUMED: system operator
PRODUCTION, CONSUMPTION = "A01", "A04"
PRODUCT, UNIT = "8716867000030", "MAW"
HOURS = 24
JUMP = Decimal(200)  # MW; a rise beyond it is told in quarter hours
MAX_BYTES = 5_000_000


class BadXml(Exception):
    """Not the document that was expected."""


def _interval(start: datetime, end: datetime) -> str:
    return f"{start:%Y-%m-%dT%H:%MZ}/{end:%Y-%m-%dT%H:%MZ}"


def _add(parent: ET.Element, name: str, value: str, *, coded: bool = False) -> None:
    element = ET.SubElement(parent, name, {"v": value})
    if coded:
        element.set("codingScheme", "A01")


def schedule_document(
    day: date,
    sender: Participant,
    units: Mapping[str, Sequence[Decimal]],
    created: datetime,
) -> ET.Element:
    """KGÜP of some units for a day. The service writes local clock times with a Z."""
    document = ET.Element("PlannedResourceScheduleDocument")
    _add(document, "DocumentIdentification", f"{sender.code}0000000000000001001")
    _add(document, "DocumentVersion", "1")
    _add(document, "DocumentType", "A14")
    _add(document, "ProcessType", "A01")
    _add(document, "SenderIdentification", sender.code, coded=True)
    _add(document, "SenderRole", ROLES[sender.role])
    _add(document, "ReceiverIdentification", RECEIVER, coded=True)
    _add(document, "ReceiverRole", OPERATOR_ROLE)
    _add(document, "CreationDateTime", f"{created:%Y-%m-%dT%H:%M:%SZ}")
    midnight = datetime.combine(day, time())  # noqa: DTZ - a clock time of the service
    whole = _interval(midnight, midnight + timedelta(hours=23, minutes=59))
    _add(document, "ResourceScheduleTimeInterval", whole)
    _add(document, "Domain", DOMAIN, coded=True)
    _add(document, "SubjectParty", sender.code, coded=True)
    _add(document, "SubjectRole", ROLES[sender.role])
    for number, (code, megawatts) in enumerate(units.items(), start=1):
        if len(megawatts) != HOURS:
            raise ValueError("a schedule has 24 hours")
        signs = {value > 0 for value in megawatts if value}
        if len(signs) > 1:
            raise ValueError("a unit either produces or consumes")
        series = ET.SubElement(document, "PlannedResourceTimeSeries")
        _add(series, "TimeSeriesIdentification", str(number))
        _add(series, "BusinessType", CONSUMPTION if signs == {False} else PRODUCTION)
        _add(series, "Product", PRODUCT)
        _add(series, "ResourceObject", code, coded=True)
        _add(series, "MeasurementUnit", UNIT)
        before = megawatts[0]
        for hour, value in enumerate(megawatts):
            start = midnight + timedelta(hours=hour)
            quarters = abs(value) - abs(before) > JUMP
            period = ET.SubElement(series, "Period")
            _add(period, "TimeInterval", _interval(start, start + timedelta(hours=1)))
            _add(period, "Resolution", "PT15M" if quarters else "PT1H")
            for position in range(1, 5 if quarters else 2):
                interval = ET.SubElement(period, "Interval")
                _add(interval, "Pos", str(position))
                _add(interval, "Qty", format(abs(value), "f"))
            before = value
    return document


def request(method: str, *content: ET.Element) -> bytes:
    """A SOAP 1.1 message that calls the method."""
    envelope = ET.Element(f"{{{ENVELOPE}}}Envelope")
    body = ET.SubElement(envelope, f"{{{ENVELOPE}}}Body")
    ET.SubElement(body, f"{{{SERVICE}}}{method}").extend(content)
    return ET.tostring(envelope, encoding="utf-8", xml_declaration=True)


def day_argument(day: date) -> ET.Element:
    element = ET.Element("tarih")
    element.text = day.isoformat()
    return element


def local(element: ET.Element) -> str:
    """The name without its namespace."""
    return element.tag.rpartition("}")[2]


def content(raw: bytes) -> ET.Element:
    """What stands in the body of a SOAP message."""
    if len(raw) > MAX_BYTES:
        raise BadXml("too long")
    try:
        text = raw.decode("utf-8-sig")
        if "<!" in text:  # comments and CDATA are not needed either
            raise BadXml("a declaration in the document")
        root = ET.fromstring(text)
    except (UnicodeDecodeError, ET.ParseError):
        raise BadXml("not XML") from None
    if root.tag != f"{{{ENVELOPE}}}Envelope":
        raise BadXml("not a SOAP message")
    body = root.find(f"{{{ENVELOPE}}}Body")
    if body is None or len(body) != 1:
        raise BadXml("no single content")
    return body[0]


def _value(parent: ET.Element, name: str) -> str:
    found = [child for child in parent if local(child) == name]
    if len(found) != 1 or (value := found[0].get("v")) is None:
        raise BadXml(f"{name} is missing")
    return value


def read_schedules(answer: ET.Element, day: date) -> dict[str, tuple[Decimal, ...]]:
    """Power per hour by unit, from a document as `schedule_document` writes it."""
    units: dict[str, tuple[Decimal, ...]] = {}
    for series in answer.iter():
        if local(series) != "PlannedResourceTimeSeries":
            continue
        code = _value(series, "ResourceObject")
        kind = _value(series, "BusinessType")
        if kind not in (PRODUCTION, CONSUMPTION) or code in units:
            raise BadXml("unexpected series")
        hours: dict[int, Decimal] = {}
        for period in series:
            if local(period) != "Period":
                continue
            try:
                start = datetime.strptime(  # noqa: DTZ007 - a clock time of the service
                    _value(period, "TimeInterval").partition("/")[0], "%Y-%m-%dT%H:%MZ"
                )
                quantities = [
                    Decimal(_value(interval, "Qty"))
                    for interval in period
                    if local(interval) == "Interval"
                ]
            except (ValueError, InvalidOperation):
                raise BadXml("unreadable period") from None
            expected = {"PT1H": 1, "PT15M": 4}.get(_value(period, "Resolution"))
            if (
                start.date() != day
                or start.minute
                or start.hour in hours
                or len(quantities) != expected
                or not all(quantity.is_finite() for quantity in quantities)
            ):
                raise BadXml("unexpected period")
            hours[start.hour] = sum(quantities, Decimal(0)) / len(quantities)
        if len(hours) != HOURS:
            raise BadXml("hours are missing")
        sign = 1 if kind == PRODUCTION else -1
        units[code] = tuple(sign * hours[hour] for hour in range(HOURS))
    return units


def _rows(answer: ET.Element, name: str) -> list[dict[str, str]]:
    return [
        {local(field): (field.text or "").strip() for field in row}
        for row in answer
        if local(row) == name
    ]


def _number(text: str) -> Decimal:
    value = Decimal(text)
    if not value.is_finite():
        raise ValueError(text)
    return value


def _moment(text: str) -> datetime:
    local_time = datetime.strptime(text, "%Y-%m-%dT%H:%M").replace(tzinfo=MARKET_TZ)
    return local_time.astimezone(UTC)


REGULATIONS = {"YAL": Regulation.UP, "YAT": Regulation.DOWN}
STATES = {"1": SystemDirection.DEFICIT, "2": SystemDirection.BALANCED, "3": SystemDirection.SURPLUS}


def read_instructions(answer: ET.Element) -> list[Instruction]:
    found: list[Instruction] = []
    try:
        for row in _rows(answer, "talimat"):
            start, end = _moment(row["baslangic"]), _moment(row["bitis"])
            megawatts = _number(row["miktar"])
            if not row["talimatNo"] or not start < end or megawatts <= 0:
                raise BadXml("unexpected instruction")
            regulation = REGULATIONS[row["tip"]]
            found.append(
                Instruction(row["talimatNo"], row["uevcb"], regulation, start, end, megawatts)
            )
    except (KeyError, ValueError, InvalidOperation):
        raise BadXml("unreadable instruction") from None
    if len({row.number for row in found}) != len(found):
        raise BadXml("a number twice")
    return found


def read_system_hours(answer: ET.Element, day: date) -> list[SystemHour]:
    hours, found = day_hours(day), dict[int, SystemHour]()
    try:
        for row in _rows(answer, "smf"):
            hour = int(row["saat"])
            if not 0 <= hour < HOURS or hour in found:
                raise BadXml("unexpected hour")
            price = float(_number(row["fiyat"]))
            found[hour] = SystemHour(hours[hour], price, STATES[row["durum"]])
    except (KeyError, ValueError, InvalidOperation):
        raise BadXml("unreadable hour") from None
    return [found[hour] for hour in sorted(found)]
