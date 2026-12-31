# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""gateways on site and their raw values"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0035"
down_revision: str | None = "0034"
branch_labels: str | None = None
depends_on: str | None = None

QUANTITY = sa.Enum(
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
)


def _own(table: str) -> list[sa.schema.SchemaItem]:
    return [
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        _to(table, "organization_id", "organization"),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    ]


def _to(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    name = op.f(f"fk_{table}_{column}_{target}")
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=name)


def upgrade() -> None:
    op.create_table(
        "field_gateway",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=True),
        sa.Column("last_seen_at", db.UtcDateTime(timezone=True), nullable=True),
        sa.Column("clock_off_seconds", sa.Double(), nullable=True),
        *_own("field_gateway"),
        _to("field_gateway", "site_id", "site"),
        sa.UniqueConstraint("key_hash", name=op.f("uq_field_gateway_key_hash")),
        sa.UniqueConstraint(
            "organization_id", "name", name=op.f("uq_field_gateway_organization_id_name")
        ),
    )
    op.create_index(op.f("ix_field_gateway_organization_id"), "field_gateway", ["organization_id"])
    op.create_table(
        "field_channel",
        sa.Column("gateway_id", sa.Integer(), nullable=False),
        sa.Column("tag", sa.String(length=64), nullable=False),
        sa.Column("quantity", QUANTITY, nullable=True),
        sa.Column("multiplier", sa.Double(), nullable=False),
        sa.Column("meter_id", sa.Integer(), nullable=True),
        sa.Column("plant_id", sa.Integer(), nullable=True),
        sa.Column("last_at", db.UtcDateTime(timezone=True), nullable=True),
        sa.Column("last_value", sa.Double(), nullable=True),
        *_own("field_channel"),
        _to("field_channel", "gateway_id", "field_gateway"),
        _to("field_channel", "meter_id", "meter"),
        _to("field_channel", "plant_id", "plant"),
        sa.UniqueConstraint("gateway_id", "tag", name=op.f("uq_field_channel_gateway_id_tag")),
        sa.UniqueConstraint(
            "meter_id", "quantity", name=op.f("uq_field_channel_meter_id_quantity")
        ),
        sa.UniqueConstraint(
            "plant_id", "quantity", name=op.f("uq_field_channel_plant_id_quantity")
        ),
    )
    op.create_index(op.f("ix_field_channel_organization_id"), "field_channel", ["organization_id"])
    op.create_table(
        "field_value",
        sa.Column("channel_id", sa.Integer(), nullable=False),
        sa.Column("at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Double(), nullable=False),
        sa.Column("timed", sa.Boolean(), nullable=False),
        _to("field_value", "channel_id", "field_channel"),
        sa.PrimaryKeyConstraint("channel_id", "at", name=op.f("pk_field_value")),
    )
    op.create_index("ix_field_value_at", "field_value", ["at"])


def downgrade() -> None:
    op.drop_table("field_value")
    op.drop_table("field_channel")
    op.drop_table("field_gateway")
