# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application settings, read from the environment (prefix GRIDOWL_)."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GRIDOWL_")

    environment: Literal["development", "production"] = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
