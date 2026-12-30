# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The approved energy of a month held against the readings of the meters."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from sqlalchemy import ColumnElement, and_, case, func, select
from sqlalchemy.orm import Session

from gridowl.core.time import day_start, next_month
from gridowl.metering import service as metering
from gridowl.metering.models import Direction, Meter, MeterReading, Quality, SettlementUnit
from gridowl.settlement.models import SettledMeter, SettledReading, Settlement

# an hour differs when it is off by more than both
LIMIT_MWH, LIMIT_SHARE = 0.001, 0.005
SAME = 1e-6  # MWh; sums closer than this are equal


class State(StrEnum):
    SAME = "same"
    DIFFERS = "differs"  # some hours are off or lack one of the two values
    EMPTY = "empty"  # nothing was read here in the whole month
    UNREAD = "unread"  # settled without readings of the meter
    UNKNOWN = "unknown"  # no meter here has this code
    ABSENT = "absent"  # a meter of the participant that the settlement does not have


@dataclass(frozen=True)
class MeterMonth:
    code: str | None
    meter_id: int | None
    name: str | None
    kind: Direction
    state: State
    own_mwh: float | None
    approved_mwh: float | None
    settled_mwh: float | None  # approved, with the share of the losses
    previous_mwh: float | None  # approved by the publication before this one
    hours_apart: int  # with both values, and too far from each other
    hours_not_approved: int  # read here only
    hours_not_read: int  # approved only
    hours_filled: int  # own values that stand in for a late reading


@dataclass(frozen=True)
class HourPair:
    hour: datetime
    own_mwh: float | None
    approved_mwh: float | None
    filled: bool
    apart: bool


@dataclass(frozen=True)
class _Approved:
    hours: int
    consumption: float
    generation: float
    settled_consumption: float
    settled_generation: float

    @property
    def kind(self) -> Direction:
        more = self.generation > self.consumption
        return Direction.GENERATION if more else Direction.CONSUMPTION

    def mwh(self, kind: Direction) -> float | None:
        value = self.consumption if kind is Direction.CONSUMPTION else self.generation
        return value if self.hours else None

    def settled(self, kind: Direction) -> float | None:
        consumes = kind is Direction.CONSUMPTION
        value = self.settled_consumption if consumes else self.settled_generation
        return value if self.hours else None


def history(session: Session, party_id: int, period: date) -> list[Settlement]:
    """Every publication of the month, the one that counts first."""
    s = Settlement
    query = select(s).where(s.party_id == party_id, s.period == period)
    return list(session.scalars(query.order_by(s.version.desc(), s.published_at.desc())))


def _approved(session: Session, settlement: Settlement) -> dict[str, _Approved]:
    """Sums by the code of the meter; one without readings has no hours."""
    r = SettledReading
    sums = (
        func.coalesce(func.sum(column), 0.0)
        for column in (
            r.consumption_mwh,
            r.generation_mwh,
            r.settled_consumption_mwh,
            r.settled_generation_mwh,
        )
    )
    query = (
        select(SettledMeter.code, func.count(r.hour), *sums)
        .outerjoin(r, r.settled_meter_id == SettledMeter.id)
        .where(SettledMeter.settlement_id == settlement.id)
        .group_by(SettledMeter.code)
    )
    return {code: _Approved(count, *values) for code, count, *values in session.execute(query)}


# of the meter's own direction
_OWN = case(
    (Meter.kind == Direction.CONSUMPTION, MeterReading.consumption_mwh),
    else_=MeterReading.generation_mwh,
)
_APPROVED = case(
    (Meter.kind == Direction.CONSUMPTION, SettledReading.consumption_mwh),
    else_=SettledReading.generation_mwh,
)
_GAP = func.abs(_OWN - _APPROVED)
_APART = and_(_GAP > LIMIT_MWH, _GAP > LIMIT_SHARE * _APPROVED)


def _count(condition: ColumnElement[bool]) -> ColumnElement[int]:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def _pairs(session: Session, settlement: Settlement) -> dict[int, tuple[int, int]]:
    """Hours with both values, and how many of them are apart, by meter."""
    query = (
        select(Meter.id, func.count(_OWN), _count(_APART))
        .join(SettledMeter, SettledMeter.code == Meter.code)
        .join(SettledReading, SettledReading.settled_meter_id == SettledMeter.id)
        .join(
            MeterReading,
            and_(
                MeterReading.meter_id == Meter.id,
                MeterReading.hour == SettledReading.hour,
                MeterReading.current,
            ),
        )
        .where(
            SettledMeter.settlement_id == settlement.id,
            Meter.organization_id == settlement.organization_id,
        )
        .group_by(Meter.id)
    )
    return {meter_id: (both, apart) for meter_id, both, apart in session.execute(query)}


def _own(
    session: Session, meters: Sequence[Meter], period: date
) -> dict[int, tuple[int, float | None, int]]:
    """Hours with a reading, their sum, and how many are stand-ins, by meter."""
    r = MeterReading
    query = (
        select(r.meter_id, func.count(_OWN), func.sum(_OWN), _count(r.quality == Quality.FILLED))
        .join(Meter, Meter.id == r.meter_id)
        .where(
            r.meter_id.in_([meter.id for meter in meters]),
            r.current,
            r.hour >= day_start(period),
            r.hour < day_start(next_month(period)),
        )
        .group_by(r.meter_id)
    )
    return {meter_id: (hours, mwh, n) for meter_id, hours, mwh, n in session.execute(query)}


def _expected(session: Session, settlement: Settlement, codes: set[str]) -> list[Meter]:
    """Meters that the settlement names, and those for which the participant acts."""
    query = (
        select(Meter, SettlementUnit)
        .outerjoin(SettlementUnit, SettlementUnit.id == Meter.settlement_unit_id)
        .where(Meter.organization_id == settlement.organization_id)
        .order_by(Meter.name)
    )
    acts: dict[int, bool] = {}
    found: list[Meter] = []
    for meter, unit in session.execute(query):
        named = meter.code in codes
        if not named and unit and meter.active:
            if unit.id not in acts:
                party_id = metering.acting_party_id(session, unit, settlement.period)
                acts[unit.id] = party_id == settlement.party_id
            named = acts[unit.id]
        if named:
            found.append(meter)
    return found


def of_month(
    session: Session, settlement: Settlement, previous: Settlement | None
) -> list[MeterMonth]:
    approved = _approved(session, settlement)
    before = _approved(session, previous) if previous else {}
    m = SettledMeter
    query = select(m.code, m.read).where(m.settlement_id == settlement.id)
    read = dict(session.execute(query).all())
    meters = _expected(session, settlement, set(approved))
    pairs, own = _pairs(session, settlement), _own(session, meters, settlement.period)

    rows: list[MeterMonth] = []
    for meter in meters:
        said = approved.get(meter.code or "")
        old = before.get(meter.code or "")
        both, apart = pairs.get(meter.id, (0, 0))
        own_hours, own_mwh, filled = own.get(meter.id, (0, None, 0))
        not_approved, not_read = own_hours - both, (said.hours if said else 0) - both
        if said is None:
            state = State.ABSENT
        elif not read[meter.code or ""]:
            state = State.UNREAD
        elif not own_hours:
            state = State.EMPTY
        elif apart or not_approved or not_read:
            state = State.DIFFERS
        else:
            state = State.SAME
        rows.append(
            MeterMonth(
                meter.code,
                meter.id,
                meter.name,
                meter.kind,
                state,
                own_mwh,
                said.mwh(meter.kind) if said else None,
                said.settled(meter.kind) if said else None,
                old.mwh(meter.kind) if old else None,
                apart,
                not_approved,
                not_read,
                filled,
            )
        )
    known = {meter.code for meter in meters}
    for code, said in sorted(approved.items()):
        if code not in known:
            old = before.get(code)
            rows.append(
                MeterMonth(
                    code,
                    None,
                    None,
                    said.kind,
                    State.UNKNOWN,
                    None,
                    said.mwh(said.kind),
                    said.settled(said.kind),
                    old.mwh(said.kind) if old else None,
                    0,
                    0,
                    said.hours,
                    0,
                )
            )
    return rows


def hours(session: Session, settlement: Settlement, meter: Meter) -> list[HourPair]:
    """Every hour of the month for one meter."""
    consumes = meter.kind is Direction.CONSUMPTION
    s, r = SettledReading, MeterReading
    start, end = day_start(settlement.period), day_start(next_month(settlement.period))
    query = (
        select(s.hour, s.consumption_mwh if consumes else s.generation_mwh)
        .join(SettledMeter, SettledMeter.id == s.settled_meter_id)
        .where(SettledMeter.settlement_id == settlement.id, SettledMeter.code == meter.code)
    )
    approved = dict(session.execute(query).all())
    query = select(r.hour, r.consumption_mwh if consumes else r.generation_mwh, r.quality).where(
        r.meter_id == meter.id, r.current, r.hour >= start, r.hour < end
    )
    own = {hour: (mwh, quality) for hour, mwh, quality in session.execute(query)}
    found: list[HourPair] = []
    for n in range(int((end - start) / timedelta(hours=1))):
        hour = start + timedelta(hours=n)
        mwh, quality = own.get(hour, (None, None))
        said = approved.get(hour)
        apart = False
        if mwh is not None and said is not None:
            apart = abs(mwh - said) > max(LIMIT_MWH, LIMIT_SHARE * said)
        found.append(HourPair(hour, mwh, said, quality is Quality.FILLED, apart))
    return found


def _differ(one: dict[str, _Approved], other: dict[str, _Approved]) -> bool:
    if one.keys() != other.keys():
        return True
    return any(
        a.hours != b.hours
        or abs(a.consumption - b.consumption) > SAME
        or abs(a.generation - b.generation) > SAME
        for a, b in ((one[code], other[code]) for code in one)
    )


def changed_since(session: Session, organization_id: int, since: datetime) -> list[Settlement]:
    """Publications received since then that changed a month which was already here."""
    s = Settlement
    query = select(s).where(s.organization_id == organization_id, s.received_at >= since)
    found: list[Settlement] = []
    for new in session.scalars(query.order_by(s.period, s.id)):
        known = history(session, new.party_id, new.period)
        after = known[known.index(new) + 1 :]
        # read together with the one before it: nobody has seen that one
        seen = bool(after) and after[0].received_at < new.received_at
        if seen and _differ(_approved(session, new), _approved(session, after[0])):
            found.append(new)
    return found
