# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Backups by hand: python -m gridowl.backup list | create | check FILE | restore FILE"""

import argparse
import logging
import sys
from pathlib import Path

from gridowl.backup import service
from gridowl.backup.vault import DamagedError
from gridowl.core.time import utc_now
from gridowl.settings import get_settings


def main() -> int:
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser(prog="python -m gridowl.backup")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="finished backups, the newest first")
    commands.add_parser("create", help="make one now")
    for name, about in (
        ("check", "read a whole backup without changing anything"),
        ("restore", "put a backup into an empty database"),
    ):
        commands.add_parser(name, help=about).add_argument("file", type=Path)
    given = parser.parse_args()
    settings = get_settings()
    try:
        if given.command == "list":
            for row in service.listed(settings):
                print(f"{row.path}  {row.size / 1e6:.1f} MB")
        elif given.command == "create":
            print(service.create(settings, utc_now()).path)
        elif given.command == "check":
            content = service.check(settings, given.file)
            print(f"whole: {content.rows} rows, {content.models} models, {content.revision}")
        else:
            service.restore(settings, given.file, print)
    except (service.RefusedError, DamagedError, OSError) as error:
        print(f"backup: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
