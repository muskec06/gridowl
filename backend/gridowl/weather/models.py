# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Weather of a site. What happened and what was forecast are never mixed (D-008)."""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from gridowl.core.db import Base, UtcDateTime
from gridowl.core.time import utc_now


class WeatherValues:
    """The variables, named as in Open-Meteo (`connectors.base.WEATHER_VARIABLES`)."""

    temperature_2m: Mapped[float]
    apparent_temperature: Mapped[float | None]
    relative_humidity_2m: Mapped[float | None]
    dew_point_2m: Mapped[float | None]
    wind_speed_10m: Mapped[float | None]
    shortwave_radiation: Mapped[float | None]
    cloud_cover: Mapped[float | None]
    precipitation: Mapped[float | None]


class WeatherActual(WeatherValues, Base):
    __tablename__ = "weather_actual"

    site_id: Mapped[int] = mapped_column(ForeignKey("site.id"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    received_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class WeatherForecast(WeatherValues, Base):
    """One hour of one fetch; older fetches stay, so the past can be asked what it knew."""

    __tablename__ = "weather_forecast"

    site_id: Mapped[int] = mapped_column(ForeignKey("site.id"), primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
    hour: Mapped[datetime] = mapped_column(UtcDateTime, primary_key=True)
