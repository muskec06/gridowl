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


class PasswordBody(BaseModel):
    old: str = Field(max_length=200)
    new: str = Field(max_length=200)


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: OrganizationKind


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: Role
    locale: Locale
    active: bool
    created_at: datetime


class MeOut(UserOut):
    organization: OrganizationOut
    host: bool = False  # an admin of the organization that runs the installation
