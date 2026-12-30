# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Errors that carry a stable code, so the user interface can explain them in its language."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from gridowl.connectors.base import ConnectorError


class Problem(Exception):
    """A request that cannot be done. `field` names the input that caused it, if one did."""

    def __init__(self, code: str, detail: str, *, status: int = 409, field: str | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status
        self.field = field


def not_found() -> Problem:
    return Problem("not_found", "not found", status=404)


def _connector_answer(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ConnectorError)
    return JSONResponse({"code": error.code, "detail": str(error), "field": None}, 502)


def _answer(_request: Request, problem: Exception) -> JSONResponse:
    assert isinstance(problem, Problem)
    body = {"code": problem.code, "detail": problem.detail, "field": problem.field}
    return JSONResponse(body, problem.status)


def install(app: FastAPI) -> None:
    app.add_exception_handler(Problem, _answer)
    app.add_exception_handler(ConnectorError, _connector_answer)
