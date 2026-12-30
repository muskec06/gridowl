# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Sends messages through a mail server (SMTP)."""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Literal

from gridowl.connectors import base
from gridowl.connectors.base import ConnectorError, Message

Security = Literal["none", "starttls", "tls"]
TIMEOUT = 15
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class SmtpNotifier:
    """`Notifier`. One connection per message: there are few of them."""

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        security: Security = "none",
        user: str = "",
        password: str = "",
    ) -> None:
        self._host = host
        self._port = port
        self._sender = sender
        self._security = security
        self._user = user
        self._password = password

    def _connect(self) -> smtplib.SMTP:
        if self._security == "tls":
            context = ssl.create_default_context()
            return smtplib.SMTP_SSL(self._host, self._port, timeout=TIMEOUT, context=context)
        server = smtplib.SMTP(self._host, self._port, timeout=TIMEOUT)
        if self._security == "starttls":
            try:
                server.starttls(context=ssl.create_default_context())
            except Exception:
                server.close()
                raise
        return server

    def send(self, message: Message) -> None:
        if self._user and self._security == "none" and self._host not in _LOOPBACK:
            raise ConnectorError(base.LOGIN_REFUSED, "mail: no password without encryption")
        mail = EmailMessage()
        mail["From"] = self._sender
        mail["To"] = message.to
        mail["Subject"] = message.subject
        mail["Date"] = formatdate()
        mail["Message-ID"] = make_msgid(domain=self._sender.rpartition("@")[2] or None)
        mail.set_content(message.text)
        try:
            with self._connect() as server:
                if self._user:
                    server.login(self._user, self._password)
                server.send_message(mail)
        except smtplib.SMTPAuthenticationError as error:
            raise ConnectorError(base.LOGIN_REFUSED, "mail: sign-in refused") from error
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError) as error:
            raise ConnectorError(base.REFUSED, "mail: message refused") from error
        except (OSError, smtplib.SMTPException) as error:
            raise ConnectorError(base.UNREACHABLE, f"mail: {type(error).__name__}") from error
