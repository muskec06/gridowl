# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application settings, read from the environment (prefix GRIDOWL_)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GRIDOWL_")

    environment: Literal["development", "production"] = "development"
    # deployment: postgresql+pg8000://user:password@host/database
    database_url: str = f"sqlite:///{REPO_ROOT / 'out' / 'gridowl.db'}"
    # built user interface; served by the backend when the directory exists
    frontend_dir: Path = REPO_ROOT / "frontend" / "dist"
    # encrypts the passwords of external systems; make one with python -m gridowl.core.secrets
    secret_key: str = ""
    # host:port values a connector may call; only the simulators for now (D-003)
    connector_hosts: list[str] = ["127.0.0.1:8100", "localhost:8100"]
    scheduler_enabled: bool = True
    session_idle_hours: int = 12
    session_max_days: int = 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
