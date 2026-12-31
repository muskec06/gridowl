# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Core endpoints: health, sign-in, users."""

import logging

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl import __version__
from gridowl.core import audit, auth
from gridowl.core.auth import AdminUser, CurrentUser
from gridowl.core.db import SessionDep, reachable
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.schemas import Health, LoginRequest, MeOut, PasswordBody, UserOut
from gridowl.settings import Settings

log = logging.getLogger(__name__)
public_router = APIRouter(tags=["core"])  # reachable without signing in
router = APIRouter(tags=["core"])


def _me(user: User, session: Session) -> MeOut:
    return MeOut.model_validate(user).model_copy(update={"host": auth.is_host(session, user)})


def parts_of(app: FastAPI) -> dict[str, bool]:
    """What must work, and whether it does."""
    parts = {"database": reachable(app.state.session_factory)}
    return parts | {name: worker.heart.alive() for name, worker in app.state.workers.items()}


@public_router.get("/health")
def health(request: Request, response: Response) -> Health:
    """For the container and the web server in front: 503 when a part is down."""
    parts = parts_of(request.app)
    if not all(parts.values()):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="ok" if all(parts.values()) else "down", version=__version__, parts=parts)


@public_router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, session: SessionDep) -> MeOut:
    settings: Settings = request.app.state.settings
    throttle: auth.LoginThrottle = request.app.state.login_throttle
    addresses: auth.LoginThrottle = request.app.state.address_throttle
    address = request.client.host if request.client else "-"
    key = f"{address}|{body.email.strip().lower()}"
    if throttle.blocked(key) or addresses.blocked(address):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts")
    result = auth.sign_in(session, body.email, body.password)
    if result is None:
        throttle.failed(key)
        addresses.failed(address)
        # the address, so that the installation can shut out who tries again and again
        log.warning("sign-in refused from %s", address)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong e-mail or password")
    throttle.succeeded(key)
    user, token = result
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=settings.session_max_days * 86400,
        httponly=True,
        secure=settings.environment == "production",
        samesite="strict",
    )
    return _me(user, session)


@public_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, session: SessionDep) -> None:
    if token := request.cookies.get(auth.COOKIE):
        auth.sign_out(session, token)
    response.delete_cookie(auth.COOKIE)


@router.get("/me")
def me(user: CurrentUser, session: SessionDep) -> MeOut:
    return _me(user, session)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordBody, request: Request, user: CurrentUser, session: SessionDep
) -> None:
    throttle: auth.LoginThrottle = request.app.state.login_throttle
    key = f"password|{user.id}"
    if throttle.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts")
    try:
        auth.change_password(session, user, body.old, body.new, request.cookies[auth.COOKIE])
    except Problem as problem:
        if problem.code == "wrong_password":
            throttle.failed(key)
        raise
    throttle.succeeded(key)


@router.post("/me/sign-out-everywhere", status_code=status.HTTP_204_NO_CONTENT)
def sign_out_everywhere(response: Response, user: CurrentUser, session: SessionDep) -> None:
    auth.end_sessions(session, user)
    audit.record(session, "sign_out_everywhere", "user_account", user.id, user=user)
    session.commit()
    response.delete_cookie(auth.COOKIE)


@router.get("/users")
def users(user: AdminUser, session: SessionDep) -> list[UserOut]:
    rows = session.scalars(auth.own(select(User), User.organization_id, user).order_by(User.name))
    return [UserOut.model_validate(row) for row in rows]
