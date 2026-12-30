# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Request and response bodies of the connector endpoints."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from gridowl.connectors.base import WriteMode
from gridowl.connectors.models import ConnectorKind

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class AccountIn(BaseModel):
    name: Text
    kind: ConnectorKind
    base_url: str = Field(max_length=300)
    user_name: Text
    # None keeps the stored password
    password: str | None = Field(default=None, min_length=1, max_length=200)
    enabled: bool = True
    party_id: int | None = None
    # `auto` is not offered
    mode: Literal[WriteMode.PREPARE, WriteMode.APPROVE] = WriteMode.PREPARE


class AccountOut(BaseModel):
    """Never contains the password."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: ConnectorKind
    base_url: str
    user_name: str
    enabled: bool
    party_id: int | None
    mode: WriteMode
    last_ok_at: datetime | None
    last_error_at: datetime | None
    last_error: str | None


class RemoteMeterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    external_id: str
    title: str
    serial: str
    is_plant: bool
    last_reading_at: datetime | None
