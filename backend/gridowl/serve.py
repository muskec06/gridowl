# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Start on a server: python -m gridowl.serve. Refuses unsafe settings, brings the database up to
date, then answers on port 8000. HTTPS is ended by the web server in front; its address is given in
FORWARDED_ALLOW_IPS, so that nobody else can claim to be another client."""

import sys

import uvicorn

from gridowl.core import logs
from gridowl.migrate import upgrade
from gridowl.settings import get_settings, problems


def main() -> int:
    settings = get_settings()
    if found := problems(settings):
        print("gridowl does not start:", *found, sep="\n  ", file=sys.stderr)
        return 1
    logs.configure()
    upgrade(settings.database_url)
    uvicorn.run(
        "gridowl.app:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        server_header=False,
        log_config=None,
        access_log=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
