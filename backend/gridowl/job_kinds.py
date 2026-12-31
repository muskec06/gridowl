# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Every job kind of the application."""

from gridowl.core.jobs import SESSION_CLEANUP
from gridowl.field.jobs import FIELD_CLEANUP
from gridowl.forecast.jobs import FORECAST_ISSUE, FORECAST_TRAIN
from gridowl.jobs.registry import JobKind
from gridowl.market.jobs import MARKET_BALANCING, MARKET_DAY_AHEAD
from gridowl.metering.jobs import FILL_GAPS, METER_SYNC
from gridowl.offers.jobs import OFFER_RESULTS
from gridowl.schedules.jobs import OPERATOR_DATA
from gridowl.settlement.jobs import PAYMENTS, SETTLEMENT_DATA
from gridowl.weather.jobs import WEATHER_ARCHIVE, WEATHER_FORECAST

JOB_KINDS: dict[str, JobKind] = {
    kind.name: kind
    for kind in (
        METER_SYNC,
        FILL_GAPS,
        WEATHER_FORECAST,
        WEATHER_ARCHIVE,
        FORECAST_TRAIN,
        FORECAST_ISSUE,
        MARKET_DAY_AHEAD,
        MARKET_BALANCING,
        OFFER_RESULTS,
        OPERATOR_DATA,
        SETTLEMENT_DATA,
        PAYMENTS,
        SESSION_CLEANUP,
        FIELD_CLEANUP,
    )
}
