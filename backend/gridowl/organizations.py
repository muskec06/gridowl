# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""Organizations of the installation, for who runs the server:

python -m gridowl.organizations list
python -m gridowl.organizations create NAME --email ADMIN [--person NAME] [--kind supplier]
python -m gridowl.organizations off ID | on ID
python -m gridowl.organizations link EMAIL    a new password link, when no admin can sign in
python -m gridowl.organizations second-factor-off EMAIL    for a lost phone, likewise
"""

import argparse
import sys

from sqlalchemy import func, select

from gridowl.core import people, second_factor
from gridowl.core.db import make_engine, make_session_factory
from gridowl.core.errors import Problem
from gridowl.core.models import Organization, OrganizationKind, User
from gridowl.settings import get_settings


def _tell(token: str) -> None:
    print("The person chooses a password within three days here (send it safely):")
    print(f"https://YOUR-ADDRESS/welcome#{token}")


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m gridowl.organizations")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    create = commands.add_parser("create", help="with its first admin")
    create.add_argument("name")
    create.add_argument("--email", required=True, help="of the first admin")
    create.add_argument("--person", help="name of the first admin")
    create.add_argument("--kind", type=OrganizationKind, default=OrganizationKind.SUPPLIER)
    for name, about in (("off", "nobody signs in, no job runs, data stays"), ("on", "again")):
        commands.add_parser(name, help=about).add_argument("id", type=int)
    commands.add_parser("link", help="a new password link").add_argument("email")
    phone = commands.add_parser("second-factor-off", help="for a lost phone")
    phone.add_argument("email")
    given = parser.parse_args()
    with make_session_factory(make_engine(get_settings().database_url))() as session:
        try:
            if given.command == "list":
                counts = {
                    row[0]: row[1]
                    for row in session.execute(
                        select(User.organization_id, func.count()).group_by(User.organization_id)
                    )
                }
                for row in session.scalars(select(Organization).order_by(Organization.id)):
                    state = "on" if row.active else "off"
                    print(f"{row.id}  {state:3}  {row.name}  ({counts.get(row.id, 0)} people)")
            elif given.command == "create":
                person = given.person or given.email.split("@")[0]
                row, token = people.create_organization(
                    session, given.name, given.kind, given.email, person
                )
                print(f"organization {row.id} created")
                _tell(token)
            elif given.command == "link":
                _tell(people.link_for(session, given.email))
            elif given.command == "second-factor-off":
                second_factor.reset_by_server(session, given.email)
                print("the second factor is off; the password alone opens the account")
            else:
                row = people.set_active(session, given.id, given.command == "on")
                print(f"organization {row.id} is {given.command}")
        except Problem as problem:
            print(f"organizations: {problem.detail}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
