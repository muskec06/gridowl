# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Replay the daily forecast over past days and print its errors.

  scripts/backtest.sh --demo --first 2026-03-01 --last 2026-04-30 --require 35
  scripts/backtest.sh --unit "Unit name" --first 2026-01-01 --last 2026-03-31

--demo works on generated data without a database; --unit reads the database of the
GRIDOWL_DATABASE_URL and stores the result there.
"""

import argparse
import sys
import time
from datetime import date
from typing import Any

from sqlalchemy import select

from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.time import market_day_period, utc_now
from gridowl.forecast import backtest
from gridowl.metering import service as metering
from gridowl.metering.models import SettlementUnit
from gridowl.settings import get_settings

NAMES = {
    "forecast": "forecast",
    "uncorrected": "  without bias correction",
    "last_day": "same hour, last known day",
    "last_week": "same hour, a week earlier",
    "week_mean": "same hour, mean of 7 days",
}


def show(results: dict[str, Any]) -> None:
    print(f"{'':28}{'hourly MAPE':>12}{'daily MAPE':>12}{'bias':>9}{'hours':>8}")
    for key, name in NAMES.items():
        m = results["methods"][key]
        errors = f"{m['mape']:>10.2f} %{m['daily_mape']:>10.2f} %{m['bias']:>7.2f} %"
        print(f"{name:28}{errors}{m['hours']:>8}")
    print(
        "by day type:",
        ", ".join(f"{k} {v['mape']:.1f} %" for k, v in results["by_day_type"].items()),
    )
    print("by hour:    ", " ".join(f"{h['mape']:.1f}" for h in results["by_hour"]))
    print(f"{results['improvement']:.1f} % less error than the last known day")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--demo", action="store_true")
    which.add_argument("--unit")
    parser.add_argument("--first", type=date.fromisoformat, required=True)
    parser.add_argument("--last", type=date.fromisoformat, required=True)
    parser.add_argument("--begin", type=date.fromisoformat, help="first day to learn from")
    parser.add_argument("--horizon", type=int, default=1, choices=range(1, 5))
    parser.add_argument("--require", type=float, help="fail below this improvement in percent")
    args = parser.parse_args()
    settings, now, started = get_settings(), utc_now(), time.monotonic()
    options: dict[str, Any] = {"horizon": args.horizon, "threads": settings.forecast_threads}

    if args.demo:
        from sim.demo.backtest import demo_source

        begin = args.begin or date(args.first.year - 2, 1, 1)
        result = backtest.run(demo_source, begin, args.first, args.last, now, **options)
        results = backtest.summarize(result)
    else:
        with make_session_factory(make_engine(settings.database_url))() as session:
            unit = session.scalar(select(SettlementUnit).where(SettlementUnit.name == args.unit))
            start = metering.first_reading(session, unit) if unit else None
            if unit is None or start is None:
                print("no such unit, or it has no readings", file=sys.stderr)
                return 2
            begin = args.begin or market_day_period(start)[0]
            source = backtest.database_source(session, unit)
            result = backtest.run(source, begin, args.first, args.last, now, **options)
            results = backtest.summarize(result)
            backtest.store(session, unit, args.first, args.last, args.horizon, now, results)
    show(results)
    print(f"{time.monotonic() - started:.0f} s")
    if args.require is not None and not results["improvement"] >= args.require:
        print(f"FAILED: at least {args.require} % is required", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
