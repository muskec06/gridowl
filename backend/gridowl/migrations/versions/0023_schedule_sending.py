# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""schedule sending"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "schedule_sending",
        sa.Column("settlement_unit_id", sa.Integer(), nullable=False),
        sa.Column("party_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("schedule", "availability", name="noticekind", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("found", sa.Boolean(), nullable=False),
        sa.Column("megawatts", sa.JSON(), nullable=False),
        sa.Column("before", sa.JSON(), nullable=True),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("connector_account_id", sa.Integer(), nullable=False),
        sa.Column(
            "state",
            sa.Enum(
                "sending",
                "unknown",
                "confirmed",
                "different",
                "failed",
                name="sendstate",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("started_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("started_by_id", sa.Integer(), nullable=True),
        sa.Column("checked_at", db.UtcDateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(length=64), nullable=True),
        sa.Column("message", sa.String(length=500), nullable=True),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["connector_account_id"],
            ["connector_account.id"],
            name=op.f("fk_schedule_sending_connector_account_id_connector_account"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_schedule_sending_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_schedule_sending_party_id_party")
        ),
        sa.ForeignKeyConstraint(
            ["settlement_unit_id"],
            ["settlement_unit.id"],
            name=op.f("fk_schedule_sending_settlement_unit_id_settlement_unit"),
        ),
        sa.ForeignKeyConstraint(
            ["started_by_id"],
            ["user_account.id"],
            name=op.f("fk_schedule_sending_started_by_id_user_account"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_sending")),
    )
    with op.batch_alter_table("schedule_sending", schema=None) as batch_op:
        batch_op.create_index(
            "ix_schedule_sending_day", ["settlement_unit_id", "day", "kind"], unique=False
        )
        batch_op.create_index(
            "ix_schedule_sending_open",
            ["settlement_unit_id", "day", "kind"],
            unique=True,
            sqlite_where=sa.text("state IN ('sending', 'unknown')"),
            postgresql_where=sa.text("state IN ('sending', 'unknown')"),
        )
        batch_op.create_index(
            batch_op.f("ix_schedule_sending_organization_id"), ["organization_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("schedule_sending", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_schedule_sending_organization_id"))
        batch_op.drop_index(
            "ix_schedule_sending_open",
            sqlite_where=sa.text("state IN ('sending', 'unknown')"),
            postgresql_where=sa.text("state IN ('sending', 'unknown')"),
        )
        batch_op.drop_index("ix_schedule_sending_day")

    op.drop_table("schedule_sending")
