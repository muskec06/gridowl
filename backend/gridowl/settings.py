# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Application settings, read from the environment (prefix GRIDOWL_)."""

from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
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
    # by the owner here: its free use excludes commercial purposes. Empty: no weather is fetched.
    weather_forecast_url: str = "http://127.0.0.1:8100/weather/v1/forecast"
    weather_archive_url: str = "http://127.0.0.1:8100/weather/v1/archive"
    # Published market prices: the simulator. The real service needs an account, and its hosts in
    # connector_hosts (docs/integrations/epias-transparency.md). Empty: no prices are fetched.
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
    # nightly backups of the database and the models; without a place there are none
    backup_dir: Path | None = None
    # raw values of gateways on site; hours made of them stay
    field_raw_days: int = 90
    forecast_threads: int = 2
    scheduler_enabled: bool = True
    session_idle_hours: int = 12
    session_max_days: int = 7


def _is_local(host: str) -> bool:
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return host.split(":")[0] == "localhost" or host.endswith(".localhost")


def problems(settings: Settings) -> list[str]:
    """Why these settings must not run in production: one line each, without any value."""
    if settings.environment != "production":
        return []
    found: list[str] = []
    if not settings.database_url.startswith("postgresql"):
        found.append("GRIDOWL_DATABASE_URL: production needs PostgreSQL")
    try:
        Fernet(settings.secret_key)
    except ValueError:
        found.append("GRIDOWL_SECRET_KEY: not set or not valid (python -m gridowl.core.secrets)")
    urls = {
        "GRIDOWL_WEATHER_FORECAST_URL": settings.weather_forecast_url,
        "GRIDOWL_WEATHER_ARCHIVE_URL": settings.weather_archive_url,
        "GRIDOWL_TRANSPARENCY_URL": settings.transparency_url,
        "GRIDOWL_TRANSPARENCY_TICKET_URL": settings.transparency_ticket_url,
        "GRIDOWL_CAS_URL": settings.cas_url,
    }
    for name, url in urls.items():
        parts = urlsplit(url)
        if url and _is_local(parts.hostname or ""):
            found.append(f"{name}: is the simulator; give the service's address or leave it empty")
        elif url and parts.scheme != "https":
            found.append(f"{name}: needs https")
    if bool(settings.weather_forecast_url) != bool(settings.weather_archive_url):
        found.append("GRIDOWL_WEATHER_*_URL: both or none")
    if bool(settings.transparency_url) != bool(settings.transparency_ticket_url):
        found.append("GRIDOWL_TRANSPARENCY_URL and _TICKET_URL: both or none")
    if any(_is_local(urlsplit(f"//{host}").hostname or "") for host in settings.connector_hosts):
        found.append("GRIDOWL_CONNECTOR_HOSTS: holds the simulator")
    if settings.smtp_host and _is_local(settings.smtp_host):
        found.append("GRIDOWL_SMTP_HOST: is the simulator; give a mail server or leave it empty")
    elif settings.smtp_host and settings.smtp_security == "none":
        found.append("GRIDOWL_SMTP_SECURITY: needs starttls or tls")
    return found


@lru_cache
def get_settings() -> Settings:
    return Settings()
