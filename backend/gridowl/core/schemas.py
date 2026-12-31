# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the core endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from gridowl.core.models import Locale, OrganizationKind, Role


class Health(BaseModel):
    """`ok`, or `down` when one of the parts does not answer."""

    status: str
    version: str
    parts: dict[str, bool]


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)
    code: str | None = Field(default=None, max_length=40)


class CodeBody(BaseModel):
    code: str = Field(max_length=40)


class SecretBody(BaseModel):
    password: str = Field(max_length=200)


class SecretOut(BaseModel):
    """For the authenticator app; shown once."""

    secret: str
    address: str
    qr: list[str]  # rows of 0 and 1


class CodesOut(BaseModel):
    """Shown once: only their hashes are kept."""

    codes: list[str]


class RulesBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    second_factor_required: bool
    separate_approval: bool


class PasswordBody(BaseModel):
    old: str = Field(max_length=200)
    new: str = Field(max_length=200)


class PersonIn(BaseModel):
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    name: str = Field(min_length=1, max_length=200)
    role: Role


class PersonChange(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    role: Role
    active: bool


class InvitationOut(BaseModel):
    """The secret part of the link; it is shown once and cannot be read again."""

    token: str


class WelcomeBody(BaseModel):
    token: str = Field(max_length=100)
    password: str = Field(max_length=200)


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: OrganizationKind
    second_factor_required: bool
    separate_approval: bool


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: Role
    locale: Locale
    active: bool
    invited: bool
    second_factor: bool
    created_at: datetime


class MeOut(UserOut):
    organization: OrganizationOut
    host: bool = False  # an admin of the organization that runs the installation
    second_factor_needed: bool  # nothing else is open until it is set up
    recovery_codes: int = 0  # left
