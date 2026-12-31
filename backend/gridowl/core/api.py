# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Core endpoints: health, sign-in, users."""

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from gridowl import __version__
from gridowl.core import auth
from gridowl.core.auth import AdminUser, CurrentUser
from gridowl.core.db import SessionDep, reachable
from gridowl.core.models import User
from gridowl.core.schemas import Health, LoginRequest, MeOut, UserOut
from gridowl.settings import Settings

public_router = APIRouter(tags=["core"])  # reachable without signing in
router = APIRouter(tags=["core"])


@public_router.get("/health")
def health(request: Request, response: Response) -> Health:
    """For the container and the web server in front: 503 when a part is down."""
    state = request.app.state
    parts = {"database": reachable(state.session_factory)}
    if state.workers:
        parts["jobs"], parts["notifications"] = (worker.heart.alive() for worker in state.workers)
    if not all(parts.values()):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="ok" if all(parts.values()) else "down", version=__version__, parts=parts)


@public_router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, session: SessionDep) -> MeOut:
    settings: Settings = request.app.state.settings
    throttle: auth.LoginThrottle = request.app.state.login_throttle
    key = f"{request.client.host if request.client else ''}|{body.email.strip().lower()}"
    if throttle.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts")
    result = auth.sign_in(session, body.email, body.password)
    if result is None:
        throttle.failed(key)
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
    return MeOut.model_validate(user)


@public_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, session: SessionDep) -> None:
    if token := request.cookies.get(auth.COOKIE):
        auth.sign_out(session, token)
    response.delete_cookie(auth.COOKIE)


@router.get("/me")
def me(user: CurrentUser) -> MeOut:
    return MeOut.model_validate(user)


@router.get("/users")
def users(user: AdminUser, session: SessionDep) -> list[UserOut]:
    rows = session.scalars(auth.own(select(User), User.organization_id, user).order_by(User.name))
    return [UserOut.model_validate(row) for row in rows]
