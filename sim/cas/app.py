# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""EPİAŞ's sign-in: tickets for a user (TGT) and for one request (ST).

Paths, fields and status codes follow the public guide. Assumed, because it does not say: a TGT
lives two hours here too, an ST one minute, and an ST is good only for the service it was made for.
"""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse

from gridowl.core.time import utc_now

Clock = Callable[[], datetime]
USER, PASSWORD = "demo", "demo"  # simulator only
TGT_LIFETIME, ST_LIFETIME = timedelta(hours=2), timedelta(minutes=1)


class CasSimulator:
    """`app` answers the clients; the other simulators ask `knows` and `use`."""

    def __init__(self, clock: Clock = utc_now) -> None:
        self._clock = clock
        self._tgts: dict[str, datetime] = {}
        self._sts: dict[str, tuple[str, datetime]] = {}
        self.app = self._make_app()

    def knows(self, tgt: str | None) -> bool:
        return tgt is not None and self._tgts.get(tgt, self._clock()) > self._clock()

    def use(self, st: str | None, service: str) -> bool:
        """Whether the ticket opens the service; it never does so twice."""
        made_for, until = self._sts.pop(st or "", ("", self._clock()))
        return made_for == service and until > self._clock()

    def _make_app(self) -> FastAPI:
        app = FastAPI()

        @app.exception_handler(RequestValidationError)
        def bad_form(request: Request, _: RequestValidationError) -> PlainTextResponse:  # pyright: ignore[reportUnusedFunction]
            # as the guide has it: 400 without a user or password, 500 without a service
            status = 400 if request.url.path.endswith("/tickets") else 500
            return PlainTextResponse("", status_code=status)

        @app.post("/v1/tickets")
        def sign_in(  # pyright: ignore[reportUnusedFunction]
            username: Annotated[str, Form()], password: Annotated[str, Form()]
        ) -> PlainTextResponse:
            if (username, password) != (USER, PASSWORD):
                raise HTTPException(401)
            tgt = f"TGT-{secrets.token_hex(16)}"
            self._tgts[tgt] = self._clock() + TGT_LIFETIME
            return PlainTextResponse(tgt, status_code=201)

        @app.post("/v1/tickets/{tgt}")
        def service_ticket(  # pyright: ignore[reportUnusedFunction]
            tgt: str, service: Annotated[str, Form()]
        ) -> PlainTextResponse:
            if not self.knows(tgt):
                raise HTTPException(404)
            st = f"ST-{secrets.token_hex(16)}"
            self._sts[st] = (service, self._clock() + ST_LIFETIME)
            return PlainTextResponse(st)

        return app
