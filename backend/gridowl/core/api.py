# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Core endpoints: health, sign-in, users."""

import logging
from collections.abc import Callable

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from gridowl import __version__
from gridowl.core import audit, auth, people, second_factor
from gridowl.core.auth import AdminUser, SignedInUser
from gridowl.core.db import SessionDep, reachable
from gridowl.core.errors import Problem
from gridowl.core.models import User
from gridowl.core.schemas import (
    CodeBody,
    CodesOut,
    Health,
    InvitationOut,
    LoginRequest,
    MeOut,
    PasswordBody,
    PersonChange,
    PersonIn,
    RulesBody,
    SecretBody,
    SecretOut,
    UserOut,
    WelcomeBody,
)
from gridowl.core.time import utc_now
from gridowl.settings import Settings

log = logging.getLogger(__name__)
public_router = APIRouter(tags=["core"])  # reachable without signing in
router = APIRouter(tags=["core"])
# the own account: also open to who still has to set up the second factor
own_router = APIRouter(tags=["core"])


def _me(user: User, session: Session) -> MeOut:
    return MeOut.model_validate(user).model_copy(
        update={
            "host": auth.is_host(session, user),
            "recovery_codes": second_factor.codes_left(session, user),
        }
    )


def _guarded[T](request: Request, key: str, code: str, act: Callable[[], T]) -> T:
    """Wrong answers of a signed-in person are counted like refused sign-ins."""
    throttle: auth.LoginThrottle = request.app.state.login_throttle
    if throttle.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts")
    try:
        answer = act()
    except Problem as problem:
        if problem.code == code:
            throttle.failed(key)
        raise
    throttle.succeeded(key)
    return answer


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
    user = auth.check_password(session, body.email, body.password)
    if user is None:
        throttle.failed(key)
        addresses.failed(address)
        # the address, so that the installation can shut out who tries again and again
        log.warning("sign-in refused from %s", address)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong e-mail or password")
    way = None
    if user.second_factor:
        code = body.code
        if not code:
            raise Problem("code_needed", "the code of the app is needed", status=401)
        # by person, not by address: whoever is here knows the password
        way = _guarded(
            request,
            f"code|{user.id}",
            "wrong_code",
            lambda: second_factor.verify(session, settings, user, code),
        )
    throttle.succeeded(key)
    token = auth.open_session(session, user, way)
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=settings.session_max_days * 86400,
        httponly=True,
        secure=settings.environment == "production",
        samesite="strict",
    )
    return _me(user, session)


class WelcomeOut(BaseModel):
    email: str


@public_router.post("/welcome")
def welcome(body: WelcomeBody, request: Request, session: SessionDep) -> WelcomeOut:
    """Choose a password with the link of an admin; the page signs in with it afterwards."""
    addresses: auth.LoginThrottle = request.app.state.address_throttle
    address = request.client.host if request.client else "-"
    if addresses.blocked(address):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts")
    try:
        person = people.choose_password(session, body.token, body.password, utc_now())
    except Problem as problem:
        if problem.code == "link_ended":
            addresses.failed(address)
        raise
    return WelcomeOut(email=person.email)


@public_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, session: SessionDep) -> None:
    if token := request.cookies.get(auth.COOKIE):
        auth.sign_out(session, token)
    response.delete_cookie(auth.COOKIE)


@own_router.get("/me")
def me(user: SignedInUser, session: SessionDep) -> MeOut:
    return _me(user, session)


@own_router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordBody, request: Request, user: SignedInUser, session: SessionDep
) -> None:
    token = request.cookies[auth.COOKIE]
    _guarded(
        request,
        f"password|{user.id}",
        "wrong_password",
        lambda: auth.change_password(session, user, body.old, body.new, token),
    )


@own_router.post("/me/second-factor")
def start_second_factor(
    body: SecretBody, request: Request, user: SignedInUser, session: SessionDep
) -> SecretOut:
    settings: Settings = request.app.state.settings
    secret, address, qr = _guarded(
        request,
        f"password|{user.id}",
        "wrong_password",
        lambda: second_factor.start(session, settings, user, body.password),
    )
    return SecretOut(secret=secret, address=address, qr=qr)


@own_router.post("/me/second-factor/confirm")
def confirm_second_factor(
    body: CodeBody, request: Request, user: SignedInUser, session: SessionDep
) -> CodesOut:
    settings: Settings = request.app.state.settings
    token = request.cookies[auth.COOKIE]
    codes = _guarded(
        request,
        f"code|{user.id}",
        "wrong_code",
        lambda: second_factor.confirm(session, settings, user, body.code, token),
    )
    return CodesOut(codes=codes)


@own_router.post("/me/second-factor/recovery-codes")
def new_recovery_codes(
    body: CodeBody, request: Request, user: SignedInUser, session: SessionDep
) -> CodesOut:
    settings: Settings = request.app.state.settings
    codes = _guarded(
        request,
        f"code|{user.id}",
        "wrong_code",
        lambda: second_factor.new_codes(session, settings, user, body.code),
    )
    return CodesOut(codes=codes)


@own_router.post("/me/second-factor/off", status_code=status.HTTP_204_NO_CONTENT)
def switch_second_factor_off(
    body: CodeBody, request: Request, user: SignedInUser, session: SessionDep
) -> None:
    settings: Settings = request.app.state.settings
    _guarded(
        request,
        f"code|{user.id}",
        "wrong_code",
        lambda: second_factor.switch_off(session, settings, user, body.code),
    )


@own_router.post("/me/sign-out-everywhere", status_code=status.HTTP_204_NO_CONTENT)
def sign_out_everywhere(response: Response, user: SignedInUser, session: SessionDep) -> None:
    auth.end_sessions(session, user)
    audit.record(session, "sign_out_everywhere", "user_account", user.id, user=user)
    session.commit()
    response.delete_cookie(auth.COOKIE)


@router.get("/users")
def users(user: AdminUser, session: SessionDep) -> list[UserOut]:
    rows = session.scalars(auth.own(select(User), User.organization_id, user).order_by(User.name))
    return [UserOut.model_validate(row) for row in rows]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def add_user(body: PersonIn, user: AdminUser, session: SessionDep) -> InvitationOut:
    _, token = people.add_person(session, user, body.email, body.name, body.role)
    return InvitationOut(token=token)


@router.put("/users/{user_id}")
def change_user(user_id: int, body: PersonChange, user: AdminUser, session: SessionDep) -> UserOut:
    row = people.change_person(session, user, user_id, body.name, body.role, body.active)
    return UserOut.model_validate(row)


@router.post("/users/{user_id}/invitation")
def invite_again(user_id: int, user: AdminUser, session: SessionDep) -> InvitationOut:
    return InvitationOut(token=people.invite_again(session, user, user_id))


@router.delete("/users/{user_id}/second-factor", status_code=status.HTTP_204_NO_CONTENT)
def reset_second_factor(user_id: int, user: AdminUser, session: SessionDep) -> None:
    second_factor.reset(session, user, user_id)


@router.get("/organization-rules")
def rules(user: AdminUser) -> RulesBody:
    return RulesBody.model_validate(user.organization)


@router.put("/organization-rules")
def change_rules(body: RulesBody, user: AdminUser, session: SessionDep) -> RulesBody:
    row = second_factor.change_rules(
        session, user, body.second_factor_required, body.separate_approval
    )
    return RulesBody.model_validate(row)
