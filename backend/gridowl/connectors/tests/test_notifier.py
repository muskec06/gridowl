# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Contract of `Notifier`, and what is special about mail."""

from collections.abc import Iterator

import pytest

from gridowl.connectors.base import ConnectorError, Message, Notifier
from gridowl.connectors.smtp import SmtpNotifier
from sim.mail.server import PASSWORD, REFUSED, USER, MailSimulator

SENDER = "gridowl@example.com"


@pytest.fixture
def mail() -> Iterator[MailSimulator]:
    with MailSimulator() as server:
        yield server


@pytest.fixture
def notifier(mail: MailSimulator) -> Notifier:
    return SmtpNotifier("127.0.0.1", mail.port, SENDER, user=USER, password=PASSWORD)


def test_a_message_arrives_as_written(notifier: Notifier, mail: MailSimulator) -> None:
    text = "Işık Ünitesi: tahmin hazır.\n.\n.başta nokta\n"
    notifier.send(Message("a@example.com", "gridowl: Tahmin hazır", text))
    [kept] = mail.messages
    assert (kept.sender, kept.to) == (SENDER, "a@example.com")
    assert (kept.subject, kept.text) == ("gridowl: Tahmin hazır", text)


def _code(notifier: Notifier, to: str = "a@example.com") -> str:
    with pytest.raises(ConnectorError) as caught:
        notifier.send(Message(to, "s", "t"))
    return caught.value.code


def test_errors_say_who_is_to_blame(notifier: Notifier, mail: MailSimulator) -> None:
    assert _code(notifier, REFUSED) == "connector_refused"
    wrong = SmtpNotifier("127.0.0.1", mail.port, SENDER, user=USER, password="wrong")
    assert _code(wrong) == "connector_login"
    # the simulator has no encryption: nothing is sent without it when it was asked for
    assert _code(SmtpNotifier("127.0.0.1", mail.port, SENDER, "starttls")) == (
        "connector_unreachable"
    )
    assert not mail.messages


def test_nobody_listens() -> None:
    with MailSimulator() as server:
        port = server.port
    assert _code(SmtpNotifier("127.0.0.1", port, SENDER)) == "connector_unreachable"


def test_a_password_never_travels_in_the_clear() -> None:
    open_line = SmtpNotifier("mail.invalid", 25, SENDER, user="u", password="p")
    assert _code(open_line) == "connector_login"
