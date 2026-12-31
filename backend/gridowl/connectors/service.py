# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Connector accounts, and the clients made from them. Other modules start here."""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx2
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gridowl.connectors import base
from gridowl.connectors.aril import ArilClient
from gridowl.connectors.base import (
    ConnectorError,
    MarketData,
    MeterSource,
    Notifier,
    OfferGateway,
    RemoteMeter,
    ScheduleGateway,
    SettlementSource,
    WeatherSource,
    WriteMode,
)
from gridowl.connectors.cas import CasClient, TicketStore
from gridowl.connectors.epys import EpysClient
from gridowl.connectors.gop import GopClient
from gridowl.connectors.models import (
    PARTICIPANT_KINDS,
    SENDING_KINDS,
    ConnectorAccount,
    ConnectorKind,
)
from gridowl.connectors.openmeteo import OpenMeteoClient
from gridowl.connectors.schemas import AccountIn
from gridowl.connectors.smtp import SmtpNotifier
from gridowl.connectors.tpys import TpysClient
from gridowl.connectors.transparency import TransparencyClient
from gridowl.core import audit, records, secrets
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import market_day_period, utc_now
from gridowl.settings import Settings

_tickets = TicketStore()
SILENT_AFTER = timedelta(hours=26)  # some are read once a day


def check_host(url: str, settings: Settings) -> None:
    """Connectors call only the hosts that the installation allows (D-003)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.netloc not in settings.connector_hosts:
        raise ConnectorError(base.HOST_NOT_ALLOWED, "this host is not allowed")


class _Row(BaseModel):
    name: str
    kind: ConnectorKind
    base_url: str
    user_name: str
    secret: str
    enabled: bool
    party_id: int | None
    mode: WriteMode


def save_account(
    session: Session,
    data: AccountIn,
    user: User,
    settings: Settings,
    account_id: int | None = None,
) -> ConnectorAccount:
    try:
        check_host(data.base_url, settings)
    except ConnectorError as error:
        raise Problem(error.code, str(error), status=422, field="base_url") from None
    old = records.get_own(session, ConnectorAccount, account_id, user) if account_id else None
    if data.kind is ConnectorKind.EPYS and data.party_id is None:
        text = "it is read for a participant"
        raise Problem("party_missing", text, status=422, field="party_id")
    if data.kind in PARTICIPANT_KINDS and data.party_id is not None:
        other = market_account(session, data.party_id, data.kind)
        if other and other is not old:
            text = "a participant has one connection to each system"
            raise Problem("one_market", text, field="party_id")
    if data.mode is not WriteMode.PREPARE:
        if data.kind not in SENDING_KINDS:
            raise Problem("mode_kind", "nothing is sent to this system", status=422, field="mode")
        if data.party_id is None:
            text = "it is sent in the name of a participant"
            raise Problem("party_missing", text, status=422, field="party_id")
    if data.password is not None:
        secret = secrets.encrypt(settings, data.password)
    elif old is None:
        raise Problem("missing", "password is required", status=422, field="password")
    elif (data.base_url, data.kind) != (old.base_url, old.kind):
        # a stored password goes only to the system and address it was entered for
        raise Problem("password_again", "enter the password again", status=422, field="password")
    else:
        secret = old.secret
    row = _Row(**data.model_dump(exclude={"password"}), secret=secret)
    if old is None:
        return records.create(session, ConnectorAccount, row, user)
    if data.password is not None:
        audit.record(session, "change_password", "connector_account", old.id, user=user)
    return records.update(session, ConnectorAccount, old.id, row, user)


def market_accounts(
    session: Session, organization_id: int, kind: ConnectorKind = ConnectorKind.GOP
) -> list[ConnectorAccount]:
    """The connections in use to the system, one per participant."""
    query = select(ConnectorAccount).where(
        ConnectorAccount.organization_id == organization_id,
        ConnectorAccount.kind == kind,
        ConnectorAccount.enabled,
        ConnectorAccount.party_id.is_not(None),
    )
    return list(session.scalars(query.order_by(ConnectorAccount.id)))


def market_account(
    session: Session, party_id: int, kind: ConnectorKind = ConnectorKind.GOP
) -> ConnectorAccount | None:
    """The participant's connection to a system that takes its offers or schedules."""
    query = select(ConnectorAccount).where(
        ConnectorAccount.party_id == party_id,
        ConnectorAccount.kind == kind,
    )
    return session.scalars(query.order_by(ConnectorAccount.id)).first()


def silent(session: Session, organization_id: int, now: datetime) -> list[ConnectorAccount]:
    """Connections in use that have only failed for more than a day."""
    a = ConnectorAccount
    since = func.coalesce(a.last_ok_at, a.created_at)
    query = select(a).where(
        a.organization_id == organization_id,
        a.enabled,
        a.last_error_at > since,
        since < now - SILENT_AFTER,
    )
    return list(session.scalars(query.order_by(a.id)))


def make_http() -> httpx2.Client:
    """Tests replace this with a client that talks to the simulator in memory."""
    return httpx2.Client(timeout=30, follow_redirects=False)


@contextmanager
def _using(account: ConnectorAccount, settings: Settings) -> Generator[tuple[str, httpx2.Client]]:
    """The account's password and a client. Notes on the account whether the system could be
    used."""
    if not account.enabled:
        raise ConnectorError("connector_disabled", "the connection is switched off")
    check_host(account.base_url, settings)
    password = secrets.decrypt(settings, account.secret)
    try:
        with make_http() as http:
            yield password, http
    except ConnectorError as error:
        account.last_error, account.last_error_at = error.code, utc_now()
        raise
    account.last_ok_at = utc_now()


@contextmanager
def meter_source(account: ConnectorAccount, settings: Settings) -> Generator[MeterSource]:
    if account.kind is not ConnectorKind.ARIL:
        raise ConnectorError("connector_kind", "this connection has no meters")
    with _using(account, settings) as (password, http):
        yield ArilClient(account.base_url, account.user_name, password, http)


def _market_cas(
    account: ConnectorAccount, password: str, http: httpx2.Client, settings: Settings
) -> CasClient:
    check_host(settings.cas_url, settings)
    return CasClient(settings.cas_url, account.user_name, password, http, _tickets)


@contextmanager
def offer_gateway(
    account: ConnectorAccount, settings: Settings, mode: WriteMode = WriteMode.PREPARE
) -> Generator[OfferGateway]:
    """The day-ahead market. It only reads, unless the caller hands over a mode that sends."""
    if account.kind is not ConnectorKind.GOP:
        raise ConnectorError("connector_kind", "this connection is not the day-ahead market")
    with _using(account, settings) as (password, http):
        cas = _market_cas(account, password, http, settings)
        yield GopClient(account.base_url, cas, http, mode)


@contextmanager
def schedule_gateway(
    account: ConnectorAccount, settings: Settings, mode: WriteMode = WriteMode.PREPARE
) -> Generator[ScheduleGateway]:
    """The system operator. It only reads, unless the caller hands over a mode that sends."""
    if account.kind is not ConnectorKind.TPYS:
        raise ConnectorError("connector_kind", "this connection takes no schedules")
    with _using(account, settings) as (password, http):
        yield TpysClient(account.base_url, account.user_name, password, http, mode)


@contextmanager
def settlement_source(account: ConnectorAccount, settings: Settings) -> Generator[SettlementSource]:
    if account.kind is not ConnectorKind.EPYS:
        raise ConnectorError("connector_kind", "this connection has no settlement data")
    with _using(account, settings) as (password, http):
        yield EpysClient(account.base_url, _market_cas(account, password, http, settings))


def test_account(
    session: Session, account: ConnectorAccount, settings: Settings
) -> list[RemoteMeter]:
    """Use the connection without changing anything. Meters the account can see, if it is a
    portal; at EPİAŞ only a new sign-in, which also proves a password that was just changed; at
    TPYS, which knows no sign-in, today's schedules are read."""
    try:
        if account.kind is ConnectorKind.ARIL:
            with meter_source(account, settings) as source:
                return source.meters()
        if account.kind is ConnectorKind.TPYS:
            with schedule_gateway(account, settings) as gateway:
                gateway.schedules(market_day_period(utc_now())[0])
            return []
        with _using(account, settings) as (password, http):
            _market_cas(account, password, http, settings).sign_in()
            return []
    finally:
        session.commit()  # keeps the health note, after an error too


def notifier(settings: Settings) -> Notifier | None:
    """The mail server of the installation; None when there is none."""
    if not settings.smtp_host:
        return None
    return SmtpNotifier(
        settings.smtp_host,
        settings.smtp_port,
        settings.smtp_sender,
        settings.smtp_security,
        settings.smtp_user,
        settings.smtp_password,
    )


def has_weather(settings: Settings) -> bool:
    """Whether the installation has a weather service; without one its jobs do nothing."""
    return bool(settings.weather_forecast_url)


def has_market_data(settings: Settings) -> bool:
    return bool(settings.transparency_url)


@contextmanager
def weather_source(settings: Settings) -> Generator[WeatherSource]:
    """The weather service of the installation."""
    with make_http() as http:
        yield OpenMeteoClient(settings.weather_forecast_url, settings.weather_archive_url, http)


@contextmanager
def market_data(settings: Settings) -> Generator[MarketData]:
    """The published prices; only the simulator until the owner allows another host (D-003)."""
    for url in (settings.transparency_url, settings.transparency_ticket_url):
        check_host(url, settings)
    with make_http() as http:
        cas = CasClient(
            settings.transparency_ticket_url,
            settings.transparency_user,
            settings.transparency_password,
            http,
            _tickets,
        )
        yield TransparencyClient(settings.transparency_url, cas, http)
