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
    # The simulator by default. The real service (docs/integrations/open-meteo.md) is switched on
    # by the owner here: its free use excludes commercial purposes.
    weather_forecast_url: str = "http://127.0.0.1:8100/weather/v1/forecast"
    weather_archive_url: str = "http://127.0.0.1:8100/weather/v1/archive"
    # Published market prices: the simulator. The real service needs an account, and its hosts in
    # connector_hosts (docs/integrations/epias-transparency.md).
    transparency_url: str = "http://127.0.0.1:8100/transparency/electricity-service"
    transparency_ticket_url: str = "http://127.0.0.1:8100/cas/v1/tickets"
    transparency_user: str = "demo"
    transparency_password: str = "demo"
    # Sign-in of the EPİAŞ market services (docs/integrations/epias-cas.md): the simulator.
    cas_url: str = "http://127.0.0.1:8100/cas/v1/tickets"
    # Mail server for notifications: the simulator by default; a real one is an owner setting.
    # Empty host: no mail, the list in the app only.
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 8125
    smtp_security: Literal["none", "starttls", "tls"] = "none"
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_sender: str = "gridowl@localhost"
    # trained forecast models; belongs in the backup together with the database
    model_dir: Path = REPO_ROOT / "out" / "models"
    forecast_threads: int = 2
    scheduler_enabled: bool = True
    session_idle_hours: int = 12
    session_max_days: int = 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
