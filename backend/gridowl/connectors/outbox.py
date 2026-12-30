# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""How something that binds goes to another system, whatever it is.

Nothing is sent twice: a row claims the matter before the system is asked, and stays open while the
outcome is not known. Then only reading the system closes it. A table of sendings needs a unique
index over what is claimed, for the rows whose state is one of OPEN."""

from collections.abc import Callable
from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from gridowl.connectors.base import UNKNOWN_OUTCOME, ConnectorError
from gridowl.core import audit, records
from gridowl.core.db import UtcDateTime, str_enum
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.records import OwnedRecord


class SendState(StrEnum):
    SENDING = "sending"  # on its way, or the program ended meanwhile
    UNKNOWN = "unknown"  # no clear answer: the system must be read
    CONFIRMED = "confirmed"  # read back: the system holds these numbers
    DIFFERENT = "different"  # the system holds something else
    FAILED = "failed"  # the system does not have it


OPEN = (SendState.SENDING, SendState.UNKNOWN)
OPEN_SQL = "state IN ('sending', 'unknown')"
GOOD = (SendState.SENDING, SendState.CONFIRMED)
LOOKING = timedelta(minutes=1)  # an answer older than this is too old to send on
RUNNING = timedelta(minutes=10)  # longer than the requests of one sending can take
ARRIVING = timedelta(minutes=1)  # until then a message without an answer may still come in


class SendingRecord(OwnedRecord):
    """One attempt to send, or the finding that the system has it already."""

    __abstract__ = True

    connector_account_id: Mapped[int] = mapped_column(ForeignKey("connector_account.id"))
    state: Mapped[SendState] = mapped_column(str_enum(SendState))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    started_by_id: Mapped[int | None] = mapped_column(ForeignKey("user_account.id"))
    checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # when the system was read
    error: Mapped[str | None] = mapped_column(String(64))
    message: Mapped[str | None] = mapped_column(String(500))  # the system's own words


def state_of(row: SendingRecord, now: datetime) -> SendState:
    """A sending that takes too long was cut off: its outcome is not known."""
    if row.state is SendState.SENDING and now >= row.started_at + RUNNING:
        return SendState.UNKNOWN
    return row.state


def claim(session: Session, row: SendingRecord) -> None:
    """From here on nobody else can send the same matter."""
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise Problem("send_open", "an earlier sending is not closed") from None


def withdraw(session: Session, row: SendingRecord) -> None:
    """Gives the claim back; nothing was sent."""
    session.delete(row)
    session.commit()


def finish(
    session: Session,
    row: SendingRecord,
    state: SendState,
    user: User,
    error: str | None = None,
    message: str | None = None,
) -> None:
    before = records.snapshot(row)
    row.state, row.error = state, error
    row.message = message[:500] if message else None
    session.flush()
    after, table = records.snapshot(row), row.__tablename__
    audit.record(session, "result", table, row.id, user=user, before=before, after=after)
    session.commit()


def transmit(
    session: Session,
    row: SendingRecord,
    user: User,
    now: datetime,
    give: Callable[[], None],
    compare: Callable[[], bool],
) -> None:
    """The one request that binds, and the look at what became of it. `compare` reads the system
    and says whether it holds the numbers of the row."""
    if now > row.started_at + LOOKING:
        withdraw(session, row)
        raise Problem("send_slow", "the system answers too slowly")
    after = records.snapshot(row)
    audit.record(session, "send", row.__tablename__, row.id, user=user, after=after)
    session.commit()
    code = message = None
    try:
        give()
    except ConnectorError as error:
        code, message = error.code, str(error)
        if code != UNKNOWN_OUTCOME:
            finish(session, row, SendState.FAILED, user, code, message)
            return
    except Exception:
        finish(session, row, SendState.UNKNOWN, user, UNKNOWN_OUTCOME)
        raise
    try:
        same = compare()
    except ConnectorError as error:
        finish(session, row, SendState.UNKNOWN, user, error.code, message or str(error))
        return
    if same:
        finish(session, row, SendState.CONFIRMED, user)
    elif code:  # without an answer it may still come in; a person looks again
        finish(session, row, SendState.UNKNOWN, user, code, message)
    else:
        finish(session, row, SendState.DIFFERENT, user)


def settle(
    session: Session, row: SendingRecord, user: User, now: datetime, *, same: bool, untouched: bool
) -> None:
    """Brings a row up to date after the system was read. `untouched`: it holds what it held before
    the sending."""
    if same:
        finish(session, row, SendState.CONFIRMED, user)
    elif row.state is SendState.FAILED:
        session.commit()
    elif row.state in OPEN and untouched:
        if now < row.started_at + ARRIVING:
            finish(session, row, SendState.UNKNOWN, user, UNKNOWN_OUTCOME, row.message)
        else:
            finish(session, row, SendState.FAILED, user, "send_not_arrived")
    else:
        finish(session, row, SendState.DIFFERENT, user)
