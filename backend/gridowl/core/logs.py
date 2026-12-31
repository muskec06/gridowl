# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""The server's log: one line per event, with the number of the request it belongs to.

Lines hold paths, codes and user numbers; never passwords, names, quantities, prices, or what was
searched for. The number is in the answer too (X-Request-ID), so a person can report it."""

import logging
import re
import secrets
import time
from contextvars import ContextVar
from datetime import UTC, datetime

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("gridowl.request")
_request: ContextVar[str] = ContextVar("request", default="-")
# PostgreSQL's errors carry the row in question as "detail"
_DETAIL = re.compile(r"""'D': (?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")""")
QUIET = "/api/health"  # asked every half minute


class _Lines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        at = datetime.fromtimestamp(record.created, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        text = record.getMessage()
        if record.exc_info:
            text += "\n" + self.formatException(record.exc_info)
        text = _DETAIL.sub("'D': ...", text)
        # a value with a line break cannot pretend to be a line of its own
        text = text.replace("\r", "").replace("\n", "\n    ")
        return f"{at} {record.levelname.lower()} {record.name} {_request.get()} {text}"


def configure() -> None:
    """For the server process; tests and commands keep their own."""
    handler = logging.StreamHandler()
    handler.setFormatter(_Lines())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    for noisy in ("httpx2", "httpcore2", "alembic"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class RequestLog:
    """Numbers and logs every request to the API; an unexpected error answers with a code."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self._app(scope, receive, send)
            return
        number = secrets.token_hex(6)
        token = _request.set(number)
        begin = time.monotonic()
        status: list[int] = []

        async def numbered(message: Message) -> None:
            if message["type"] == "http.response.start":
                status.append(message["status"])
                MutableHeaders(scope=message)["X-Request-ID"] = number
            await send(message)

        try:
            await self._app(scope, receive, numbered)
        except Exception:
            log.exception("unexpected error in %s %s", scope["method"], scope["path"])
            if status:  # the answer has begun
                raise
            body = {"code": "internal", "detail": "unexpected error", "field": None}
            await JSONResponse(body, 500)(scope, receive, numbered)
        finally:
            if scope["path"] != QUIET or status != [200]:
                spent = round(1000 * (time.monotonic() - begin))
                log.info(
                    "%s %s %s %d ms",
                    scope["method"],
                    scope["path"],
                    status[0] if status else "-",
                    spent,
                )
            _request.reset(token)
