# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Connector accounts, and the clients made from them. Other modules start here."""

from collections.abc import Generator
from contextlib import contextmanager
from urllib.parse import urlsplit

import httpx2
from pydantic import BaseModel
from sqlalchemy.orm import Session

from gridowl.connectors import base
from gridowl.connectors.aril import ArilClient
from gridowl.connectors.base import (
    ConnectorError,
    MarketData,
    MeterSource,
    Notifier,
    RemoteMeter,
    WeatherSource,
)
from gridowl.connectors.models import ConnectorAccount, ConnectorKind
from gridowl.connectors.openmeteo import OpenMeteoClient
from gridowl.connectors.schemas import AccountIn
from gridowl.connectors.smtp import SmtpNotifier
from gridowl.connectors.transparency import TransparencyClient
from gridowl.core import audit, records, secrets
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.time import utc_now
from gridowl.settings import Settings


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
    if data.password is not None:
        secret = secrets.encrypt(settings, data.password)
    elif old is None:
        raise Problem("missing", "password is required", status=422, field="password")
    elif data.base_url != old.base_url:
        # a stored password goes only to the address it was entered for
        raise Problem("password_again", "enter the password again", status=422, field="password")
    else:
        secret = old.secret
    row = _Row(**data.model_dump(exclude={"password"}), secret=secret)
    if old is None:
        return records.create(session, ConnectorAccount, row, user)
    if data.password is not None:
        audit.record(session, "change_password", "connector_account", old.id, user=user)
    return records.update(session, ConnectorAccount, old.id, row, user)


def make_http() -> httpx2.Client:
    """Tests replace this with a client that talks to the simulator in memory."""
    return httpx2.Client(timeout=30, follow_redirects=False)


@contextmanager
def meter_source(account: ConnectorAccount, settings: Settings) -> Generator[MeterSource]:
    """The account's client. Notes on the account whether the system could be used."""
    if not account.enabled:
        raise ConnectorError("connector_disabled", "the connection is switched off")
    check_host(account.base_url, settings)
    password = secrets.decrypt(settings, account.secret)
    try:
        with make_http() as http:
            yield ArilClient(account.base_url, account.user_name, password, http)
    except ConnectorError as error:
        account.last_error, account.last_error_at = error.code, utc_now()
        raise
    account.last_ok_at = utc_now()


def remote_meters(
    session: Session, account: ConnectorAccount, settings: Settings
) -> list[RemoteMeter]:
    """Meters the account can see; also the connection test."""
    try:
        with meter_source(account, settings) as source:
            return source.meters()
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
        yield TransparencyClient(
            settings.transparency_url,
            settings.transparency_ticket_url,
            settings.transparency_user,
            settings.transparency_password,
            http,
        )
