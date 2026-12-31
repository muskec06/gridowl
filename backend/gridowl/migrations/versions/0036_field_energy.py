# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""energy from the counters of gateways"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0036"
down_revision: str | None = "0035"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    with op.batch_alter_table("field_channel") as batch:
        batch.add_column(
            sa.Column("earlier_multipliers", sa.JSON(), nullable=False, server_default="[]")
        )
    op.create_table(
        "field_quarter",
        sa.Column("meter_id", sa.Integer(), nullable=False),
        sa.Column(
            "quantity",
            sa.Enum(
                "energy_in",
                "energy_out",
                "reactive_inductive",
                "reactive_capacitive",
                "power",
                "voltage",
                "power_factor",
                name="quantity",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("start", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("kwh", sa.Double(), nullable=False),
        sa.Column("estimated", sa.Boolean(), nullable=False),
        sa.Column("spread_minutes", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["meter_id"], ["meter.id"], name=op.f("fk_field_quarter_meter_id_meter")
        ),
        sa.PrimaryKeyConstraint("meter_id", "quantity", "start", name=op.f("pk_field_quarter")),
    )
    op.create_table(
        "field_event",
        sa.Column("channel_id", sa.Integer(), nullable=False),
        sa.Column("at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "overflow", "reset", "replaced", name="eventkind", native_enum=False, length=32
            ),
            nullable=False,
        ),
        sa.Column("before", sa.Double(), nullable=False),
        sa.Column("after", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(
            ["channel_id"],
            ["field_channel.id"],
            name=op.f("fk_field_event_channel_id_field_channel"),
        ),
        sa.PrimaryKeyConstraint("channel_id", "at", name=op.f("pk_field_event")),
    )


def downgrade() -> None:
    op.drop_table("field_event")
    op.drop_table("field_quarter")
    with op.batch_alter_table("field_channel") as batch:
        batch.drop_column("earlier_multipliers")
