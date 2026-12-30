# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A mail server that delivers nothing: it keeps the last messages for tests and the demo."""

import base64
import socketserver
import threading
from collections import deque
from dataclasses import dataclass
from email import message_from_bytes, policy

USER, PASSWORD = "sim-mail", "sim-mail-password"
REFUSED = "refused@example.com"  # the recipient this server does not know


@dataclass(frozen=True)
class KeptMessage:
    sender: str
    to: str
    subject: str
    text: str


class _Session(socketserver.StreamRequestHandler):
    def _say(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())

    def _keep(self, message: KeptMessage) -> None:
        assert isinstance(self.server, MailSimulator)
        self.server.messages.append(message)

    def _data(self, recipients: list[str]) -> None:
        self._say("354 go on")
        lines: list[bytes] = []
        while (line := self.rfile.readline()) not in (b".\r\n", b""):
            lines.append(line[1:] if line.startswith(b".") else line)
        mail = message_from_bytes(b"".join(lines), policy=policy.default)
        body = mail.get_body(("plain",))
        text = str(body.get_content()).replace("\r\n", "\n") if body else ""
        for to in recipients:
            kept = KeptMessage(str(mail["From"]), to, str(mail["Subject"]), text)
            self._keep(kept)
        self._say("250 kept")

    def _auth(self, argument: str) -> None:
        given = argument.partition(" ")[2]
        wanted = base64.b64encode(f"\0{USER}\0{PASSWORD}".encode()).decode()
        self._say("235 welcome" if given == wanted else "535 wrong user or password")

    def handle(self) -> None:
        recipients: list[str] = []
        self._say("220 gridowl mail simulator")
        while line := self.rfile.readline():
            command, _, argument = line.decode().strip().partition(" ")
            match command.upper():
                case "EHLO":
                    self._say("250-simulator")
                    self._say("250 AUTH PLAIN")
                case "AUTH":
                    self._auth(argument)
                case "RCPT":
                    to = argument.partition("<")[2].partition(">")[0]
                    if to == REFUSED:
                        self._say("550 no such user")
                    else:
                        recipients.append(to)
                        self._say("250 ok")
                case "DATA":
                    self._data(recipients)
                    recipients = []
                case "RSET":
                    recipients = []
                    self._say("250 ok")
                case "HELO" | "MAIL" | "NOOP":
                    self._say("250 ok")
                case "QUIT":
                    self._say("221 bye")
                    return
                case _:
                    self._say("502 not known")


class MailSimulator(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port: int = 0) -> None:
        super().__init__(("127.0.0.1", port), _Session)
        self.messages: deque[KeptMessage] = deque(maxlen=200)

    @property
    def port(self) -> int:
        return int(self.server_address[1])

    def __enter__(self) -> "MailSimulator":
        threading.Thread(target=self.serve_forever, args=(0.05,), name="mail", daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.shutdown()
        self.server_close()
