# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Settlement data of the participants. Other modules use only these functions."""

from collections.abc import Sequence
from dataclasses import asdict
from datetime import date, datetime

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from gridowl.connectors.base import (
    ApprovedHour,
    ApprovedMeter,
    SettledHour,
    SettlementSource,
    SettlementVersion,
)
from gridowl.connectors.models import ConnectorAccount
from gridowl.settlement.comparison import changed_since, history
from gridowl.settlement.deviation import left_schedule
from gridowl.settlement.models import SettledImbalance, SettledMeter, SettledReading, Settlement
from gridowl.settlement.payments import due, short

__all__ = ["changed_since", "due", "fetch", "history", "latest", "left_schedule", "short"]


def latest(session: Session, party_id: int, period: date) -> Settlement | None:
    """The settlement of the month that counts now."""
    return next(iter(history(session, party_id, period)), None)


def _values(hour: ApprovedHour | SettledHour) -> dict[str, float]:
    return {name: value for name, value in asdict(hour).items() if name != "start"}


def _store(
    session: Session,
    account: ConnectorAccount,
    party_id: int,
    version: SettlementVersion,
    meters: Sequence[ApprovedMeter],
    detail: Sequence[SettledHour],
    now: datetime,
) -> int:
    settlement = Settlement(
        organization_id=account.organization_id,
        party_id=party_id,
        period=version.period,
        version=version.version,
        published_at=version.published_at,
        received_at=now,
    )
    session.add(settlement)
    session.flush()
    rows = [SettledMeter(settlement_id=settlement.id, code=m.code, read=m.read) for m in meters]
    session.add_all(rows)
    session.flush()
    readings = [
        {"settled_meter_id": row.id, "hour": hour.start, **_values(hour)}
        for row, meter in zip(rows, meters, strict=True)
        for hour in meter.hours
    ]
    if readings:
        session.execute(insert(SettledReading), readings)
    if detail:
        rows_of_detail = [
            {"settlement_id": settlement.id, "hour": hour.start, **_values(hour)} for hour in detail
        ]
        session.execute(insert(SettledImbalance), rows_of_detail)
    return len(readings)


def fetch(
    session: Session,
    account: ConnectorAccount,
    source: SettlementSource,
    period: date,
    now: datetime,
) -> tuple[int, int]:
    """Store the publications of a month that are not known yet: how many, and their hours."""
    party_id = account.party_id
    if party_id is None:
        raise ValueError("the connection has no participant")
    s = Settlement
    query = select(s.version, s.published_at).where(s.party_id == party_id, s.period == period)
    known = {(version, published) for version, published in session.execute(query)}
    new = hours = 0
    for version in source.versions(period):
        if (version.version, version.published_at) not in known:
            meters = source.approved_meters(version)
            detail = source.settled_hours(version)
            hours += _store(session, account, party_id, version, meters, detail, now)
            new += 1
    return new, hours
