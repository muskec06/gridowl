# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""What must not run in production."""

import pytest
from cryptography.fernet import Fernet

from gridowl import serve
from gridowl.settings import Settings, problems

SAFE = {
    "environment": "production",
    "database_url": "postgresql+pg8000://gridowl:x@db/gridowl",
    "secret_key": Fernet.generate_key().decode(),
    "connector_hosts": ["market.example"],
    "weather_forecast_url": "",
    "weather_archive_url": "",
    "transparency_url": "https://market.example/data",
    "transparency_ticket_url": "https://market.example/tickets",
    "cas_url": "",
    "smtp_host": "",
}


def test_development_starts_as_it_is() -> None:
    assert problems(Settings(environment="development")) == []


def test_the_defaults_do_not_run_in_production() -> None:
    names = {line.split(":")[0] for line in problems(Settings(environment="production"))}
    assert names == {
        "GRIDOWL_DATABASE_URL",
        "GRIDOWL_SECRET_KEY",
        "GRIDOWL_WEATHER_FORECAST_URL",
        "GRIDOWL_WEATHER_ARCHIVE_URL",
        "GRIDOWL_TRANSPARENCY_URL",
        "GRIDOWL_TRANSPARENCY_TICKET_URL",
        "GRIDOWL_CAS_URL",
        "GRIDOWL_CONNECTOR_HOSTS",
        "GRIDOWL_SMTP_HOST",
    }


def test_safe_settings_start() -> None:
    assert problems(Settings.model_validate(SAFE)) == []


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("secret_key", "short"),
        ("transparency_url", "http://market.example/data"),
        ("transparency_url", ""),
        ("weather_forecast_url", "https://weather.example"),
        ("cas_url", "https://localhost:8100/cas"),
        ("connector_hosts", ["market.example", "[::1]:8100"]),
        ("smtp_host", "mail.example"),
    ],
)
def test_one_unsafe_setting_is_enough(name: str, value: object) -> None:
    assert len(problems(Settings.model_validate(SAFE | {name: value}))) == 1


def test_the_reason_holds_no_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    unsafe = Settings.model_validate(SAFE | {"secret_key": "hunter2"})
    monkeypatch.setattr(serve, "get_settings", lambda: unsafe)
    assert serve.main() == 1
    error = capsys.readouterr().err
    assert "GRIDOWL_SECRET_KEY" in error
    assert "hunter2" not in error
