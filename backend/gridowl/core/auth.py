# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Passwords, sign-in sessions and the access rules used by every endpoint."""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import timedelta
from typing import Annotated, Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.orm import Session

from gridowl.core import audit
from gridowl.core.db import SessionDep
from gridowl.core.errors import Problem
from gridowl.core.models import AuthSession, Organization, Role, User
from gridowl.core.time import utc_now
from gridowl.settings import Settings

COOKIE = "gridowl_session"
MIN_PASSWORD_LENGTH = 12
_TOUCH_AFTER = timedelta(minutes=5)

_hasher = PasswordHasher()
_unknown_user_hash = _hasher.hash(secrets.token_urlsafe())


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must have at least {MIN_PASSWORD_LENGTH} characters")
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


class LoginThrottle:
    """At most `limit` failed sign-ins per key in a sliding window (one process, D-005)."""

    def __init__(self, limit: int = 10, window_seconds: float = 900) -> None:
        self.limit = limit
        self.window = window_seconds
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)

    def blocked(self, key: str) -> bool:
        failures = self._failures.get(key)
        if failures is None:
            return False
        while failures and failures[0] < time.monotonic() - self.window:
            failures.popleft()
        if not failures:
            del self._failures[key]
            return False
        return len(failures) >= self.limit

    def failed(self, key: str) -> None:
        self._failures[key].append(time.monotonic())

    def succeeded(self, key: str) -> None:
        self._failures.pop(key, None)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def check_password(session: Session, email: str, password: str) -> User | None:
    """The person with these credentials; a refusal is in the audit log."""
    user = session.scalar(select(User).where(User.email == email.strip().lower()))
    # an unknown e-mail costs the same time as a wrong password
    valid = verify_password(user.password_hash if user else _unknown_user_hash, password)
    if user is None or not valid or not user.active or not user.organization.active:
        audit.record(session, "login_failed", "user", user.id if user else None, user=user)
        session.commit()
        return None
    return user


def open_session(session: Session, user: User, second_factor: str | None = None) -> str:
    """After every check: a new cookie value."""
    token = secrets.token_urlsafe(32)
    session.add(AuthSession(token_hash=token_hash(token), user_id=user.id))
    after = {"second_factor": second_factor} if second_factor else None
    audit.record(session, "login", "user", user.id, user=user, after=after)
    session.commit()
    return token


def sign_out(session: Session, token: str) -> None:
    row = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    if row is None:
        return
    audit.record(session, "logout", "user", row.user_id, user=row.user)
    session.delete(row)
    session.commit()


def end_sessions(session: Session, user: User, except_token: str | None = None) -> int:
    """Sign the person out everywhere, but for the given browser."""
    query = delete(AuthSession).where(AuthSession.user_id == user.id)
    if except_token:
        query = query.where(AuthSession.token_hash != token_hash(except_token))
    return len(session.scalars(query.returning(AuthSession.id)).all())


def change_password(session: Session, user: User, old: str, new: str, token: str) -> None:
    """The other browsers are signed out: the old password may have been known to somebody."""
    if not verify_password(user.password_hash, old):
        raise Problem("wrong_password", "this is not the password", status=422, field="old")
    try:
        user.password_hash = hash_password(new)
    except ValueError as error:
        raise Problem("password_short", str(error), status=422, field="new") from None
    if old == new:
        raise Problem("password_same", "it is the old one", status=422, field="new")
    end_sessions(session, user, except_token=token)
    audit.record(session, "change_password", "user_account", user.id, user=user)
    session.commit()


def delete_expired(session: Session, settings: Settings) -> int:
    """Delete sessions that ended by time; return how many."""
    now = utc_now()
    deleted = session.scalars(
        delete(AuthSession)
        .where(
            or_(
                AuthSession.last_used_at < now - timedelta(hours=settings.session_idle_hours),
                AuthSession.created_at < now - timedelta(days=settings.session_max_days),
            )
        )
        .returning(AuthSession.id)
    ).all()
    session.commit()
    return len(deleted)


def signed_in_user(request: Request, session: SessionDep) -> User:
    """Also who still has to set up the second factor: for the own account only."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "not signed in")
    token = request.cookies.get(COOKIE)
    if not token:
        raise unauthorized
    settings: Settings = request.app.state.settings
    row = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    now = utc_now()
    if (
        row is None
        or now - row.last_used_at > timedelta(hours=settings.session_idle_hours)
        or now - row.created_at > timedelta(days=settings.session_max_days)
        or not row.user.active
        or not row.user.organization.active
    ):
        raise unauthorized
    if now - row.last_used_at > _TOUCH_AFTER:
        row.last_used_at = now
        session.commit()
    return row.user


SignedInUser = Annotated[User, Depends(signed_in_user)]


def current_user(user: SignedInUser) -> User:
    if user.second_factor_needed:
        raise Problem("second_factor_needed", "set up the second factor first", status=403)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """Dependency that lets only the given roles in; admin always passes."""

    def check(user: CurrentUser) -> User:
        if user.role != Role.ADMIN and user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "not allowed for this role")
        return user

    return check


AdminUser = Annotated[User, Depends(require_role(Role.ADMIN))]
OperatorUser = Annotated[User, Depends(require_role(Role.OPERATOR))]


def host_organization_id(session: Session) -> int | None:
    """The organization that runs the installation: the first one (D-079)."""
    return session.scalar(select(func.min(Organization.id)))


def is_host(session: Session, user: User) -> bool:
    return user.role == Role.ADMIN and user.organization_id == host_organization_id(session)


def _host_user(user: AdminUser, session: SessionDep) -> User:
    if not is_host(session, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not allowed for this organization")
    return user


HostUser = Annotated[User, Depends(_host_user)]


def own[*Ts](query: Select[*Ts], column: Any, user: User) -> Select[*Ts]:
    """Limit a query to the user's organization: own(select(User), User.organization_id, user)."""
    return query.where(column == user.organization_id)
