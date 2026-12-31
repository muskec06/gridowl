# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Tells every person once per day and subject, in the list and by mail."""

import logging
from collections.abc import Sequence
from datetime import datetime, timedelta
from itertools import groupby

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from gridowl.connectors.base import REFUSED, ConnectorError, Message, Notifier
from gridowl.core import audit
from gridowl.core.models import Role, User
from gridowl.core.time import market_day_period
from gridowl.notify import texts
from gridowl.notify.events import Event
from gridowl.notify.models import Kind, MailState, Notification, NotificationSettings

log = logging.getLogger(__name__)
GIVE_UP = timedelta(hours=2)  # later the news is old
SHOWN = timedelta(days=14)
MOST = 50


def settings_of(session: Session, user: User) -> NotificationSettings:
    """What the person chose; everything is on until something is changed."""
    row = session.get(NotificationSettings, user.id)
    return row or NotificationSettings(user_id=user.id, email=True, muted=[])


def set_settings(session: Session, user: User, email: bool, muted: Sequence[Kind]) -> None:
    row = settings_of(session, user)
    before = {"email": row.email, "muted": row.muted}
    row.email, row.muted = email, sorted({kind.value for kind in muted})
    session.add(row)
    after = {"email": row.email, "muted": row.muted}
    audit.record(
        session, "update", "notification_settings", user.id, user=user, before=before, after=after
    )
    session.commit()


def record(
    session: Session, organization_id: int, events: Sequence[Event], now: datetime, by_mail: bool
) -> int:
    """New rows for what a person has not been told today."""
    if not events:
        return 0
    day = market_day_period(now)[0]
    n = Notification
    told = {
        tuple(row)
        for row in session.execute(
            select(n.user_id, n.kind, n.subject).where(
                n.organization_id == organization_id, n.day == day
            )
        )
    }
    users = session.scalars(
        select(User).where(User.organization_id == organization_id, User.active)
    ).all()
    new = 0
    for user in users:
        chosen = settings_of(session, user)
        for event in events:
            if event.admins_only and user.role is not Role.ADMIN:
                continue
            if event.kind in chosen.muted or (user.id, event.kind, event.subject) in told:
                continue
            session.add(
                Notification(
                    organization_id=organization_id,
                    user_id=user.id,
                    kind=event.kind,
                    subject=event.subject,
                    day=day,
                    data=event.data,
                    created_at=now,
                    mail=MailState.PENDING if by_mail and chosen.email else MailState.NONE,
                )
            )
            new += 1
    session.commit()
    return new


def deliver(session: Session, notifier: Notifier, now: datetime) -> int:
    """Send what is pending, one message per person. A server that is away is asked again at the
    next look, until the news is old."""
    session.execute(
        update(Notification)
        .where(Notification.mail == MailState.PENDING, Notification.created_at < now - GIVE_UP)
        .values(mail=MailState.FAILED)
    )
    session.commit()
    pending = session.execute(
        select(User, Notification)
        .join(User, User.id == Notification.user_id)
        .where(Notification.mail == MailState.PENDING, User.active)
        .order_by(User.id, Notification.id)
    ).all()
    sent = 0
    for user, pairs in groupby(pending, key=lambda row: row[0]):
        rows = [pair[1] for pair in pairs]
        subject, text = texts.mail(rows, user.locale)
        try:
            notifier.send(Message(user.email, subject, text))
        except ConnectorError as error:
            log.warning("mail not sent: %s", error)
            if error.code != REFUSED:
                return sent  # the server, not the address: nobody else would get through
            state = MailState.FAILED
        else:
            state = MailState.SENT
            sent += 1
        for row in rows:
            row.mail = state
        after = {"user_id": user.id, "notifications": [row.id for row in rows], "state": state}
        audit.record(
            session,
            "send_mail",
            "notification",
            organization_id=user.organization_id,
            after=after,
        )
        session.commit()
    return sent


def recent(session: Session, user: User, now: datetime) -> list[Notification]:
    """The newest first."""
    query = (
        select(Notification)
        .where(Notification.user_id == user.id, Notification.created_at >= now - SHOWN)
        .order_by(Notification.id.desc())
        .limit(MOST)
    )
    return list(session.scalars(query))


def unread(session: Session, user: User, now: datetime) -> int:
    query = (
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.user_id == user.id,
            Notification.read_at.is_(None),
            Notification.created_at >= now - SHOWN,
        )
    )
    return session.scalar(query) or 0


def mark_read(session: Session, user: User, up_to: int, now: datetime) -> None:
    """Up to the newest one the person has seen; one that came in meanwhile stays unread."""
    session.execute(
        update(Notification)
        .where(
            Notification.user_id == user.id,
            Notification.id <= up_to,
            Notification.read_at.is_(None),
        )
        .values(read_at=now)
    )
    session.commit()
