# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""A gateway that sends to a running gridowl: python -m sim.field --key gwf_... [--hours 24].

Sends the last hours first and then a reading every minute until it is stopped.
"""

import argparse
import time
from datetime import timedelta
from typing import Any

import httpx2

from gridowl.core.time import utc_now
from sim.demo import consumption
from sim.field.site import Analyser, Gateway


def main() -> None:
    options = argparse.ArgumentParser(prog="sim.field")
    options.add_argument("--key", required=True)
    options.add_argument("--url", default="http://127.0.0.1:8000")
    options.add_argument("--hours", type=int, default=24)
    given = options.parse_args()

    with httpx2.Client(base_url=given.url, timeout=30) as client:

        def post(batch: dict[str, Any]) -> int:
            headers = {"Authorization": f"Bearer {given.key}"}
            try:
                answer = client.post("/api/field/v1/readings", json=batch, headers=headers)
            except httpx2.TransportError as error:
                print(f"not sent: {type(error).__name__}")
                return 503
            print(answer.status_code, answer.text[:200])
            return answer.status_code

        now = utc_now().replace(second=0, microsecond=0)
        began = now - timedelta(days=30)
        meters = [meter.meter_id for meter in consumption.METERS[:2]]
        gateway = Gateway({f"m{n}": Analyser(m, began) for n, m in enumerate(meters, 1)}, post)
        for n in range(given.hours * 4, 0, -1):
            gateway.read(now - n * timedelta(minutes=15))
        while True:
            gateway.read(utc_now().replace(second=0, microsecond=0))
            gateway.send(utc_now())
            time.sleep(60)


if __name__ == "__main__":
    main()
