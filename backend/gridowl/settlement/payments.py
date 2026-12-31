# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Invoices of the market operator and the collateral it holds. Nothing here pays."""

from dataclasses import asdict
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.connectors.base import SettlementSource
from gridowl.connectors.models import ConnectorAccount
from gridowl.settlement.models import CollateralState, SettlementInvoice

SOON = timedelta(days=3)  # an invoice due on Monday is told on Friday
KURUS = 0.005
DEVIATION = ("KÜPST", "KUPST", "Programından Sapma", "Planından Sapma")


def fetch_invoices(
    session: Session, account: ConnectorAccount, source: SettlementSource, first: date, last: date
) -> tuple[int, int]:
    """New and changed invoices. The number stays, the state of payment does not."""
    party_id = account.party_id
    if party_id is None:
        raise ValueError("the connection has no participant")
    new = changed = 0
    for found in source.invoices(first, last):
        i = SettlementInvoice
        row = session.scalar(select(i).where(i.party_id == party_id, i.number == found.number))
        values = {
            "period": found.period,
            "version": found.version,
            "issued_on": found.issued_on,
            "due_on": found.due_on,
            "paid": found.paid,
            "total": found.total,
            "items": [asdict(item) for item in found.items],
        }
        if row is None:
            session.add(
                SettlementInvoice(
                    organization_id=account.organization_id,
                    party_id=party_id,
                    number=found.number,
                    **values,
                )
            )
            new += 1
        elif any(getattr(row, name) != value for name, value in values.items()):
            for name, value in values.items():
                setattr(row, name, value)
            changed += 1
    session.flush()
    return new, changed


def _last(session: Session, party_id: int) -> CollateralState | None:
    c = CollateralState
    return session.scalars(select(c).where(c.party_id == party_id).order_by(c.id.desc())).first()


def fetch_collateral(
    session: Session, account: ConnectorAccount, source: SettlementSource, now: datetime
) -> bool:
    """Whether it changed."""
    party_id = account.party_id
    if party_id is None:
        raise ValueError("the connection has no participant")
    found, last = source.collateral(), _last(session, party_id)
    if last and (last.required, last.posted, last.complete_by) == (
        found.required,
        found.posted,
        found.complete_by,
    ):
        last.checked_at = now
        return False
    session.add(
        CollateralState(
            organization_id=account.organization_id,
            party_id=party_id,
            required=found.required,
            posted=found.posted,
            complete_by=found.complete_by,
            since=now,
            checked_at=now,
        )
    )
    session.flush()
    return True


def invoices(session: Session, organization_id: int) -> list[SettlementInvoice]:
    """Newest first."""
    i = SettlementInvoice
    query = select(i).where(i.organization_id == organization_id)
    return list(session.scalars(query.order_by(i.issued_on.desc(), i.id.desc())))


def deviation_charged(session: Session, party_id: int, period: date) -> float | None:
    """What the invoices of the month hold for leaving the schedule, without VAT; None without
    such an item. ASSUMED: it is known by its name, the codes are not documented."""
    i = SettlementInvoice
    rows = session.scalars(select(i).where(i.party_id == party_id, i.period == period))
    amounts = [
        float(item["amount"])
        for row in rows
        for item in row.items
        if any(word in f"{item['code']} {item['name']}" for word in DEVIATION)
    ]
    return sum(amounts) if amounts else None


def due(session: Session, organization_id: int, today: date) -> list[SettlementInvoice]:
    """Unpaid debts that are due soon or are late."""
    i = SettlementInvoice
    query = select(i).where(
        i.organization_id == organization_id,
        i.paid.is_(False),
        i.total < 0,
        i.due_on <= today + SOON,
    )
    return list(session.scalars(query.order_by(i.due_on, i.id)))


def collateral(session: Session, organization_id: int) -> list[CollateralState]:
    """The state that counts, of each participant."""
    c = CollateralState
    newest = select(func.max(c.id)).where(c.organization_id == organization_id).group_by(c.party_id)
    return list(session.scalars(select(c).where(c.id.in_(newest)).order_by(c.party_id)))


def short(session: Session, organization_id: int) -> list[CollateralState]:
    return [row for row in collateral(session, organization_id) if row.missing > KURUS]
