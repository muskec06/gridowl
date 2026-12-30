# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
"""settlement"""

import sqlalchemy as sa
from alembic import op

from gridowl.core import db

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "settlement",
        sa.Column("party_id", sa.Integer(), nullable=False),
        sa.Column("period", sa.Date(), nullable=False),
        sa.Column("version", sa.Date(), nullable=False),
        sa.Column("published_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("received_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", db.UtcDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_settlement_organization_id_organization"),
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_settlement_party_id_party")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_settlement")),
        sa.UniqueConstraint(
            "party_id",
            "period",
            "version",
            "published_at",
            name=op.f("uq_settlement_party_id_period_version_published_at"),
        ),
    )
    with op.batch_alter_table("settlement", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_settlement_organization_id"), ["organization_id"], unique=False
        )

    op.create_table(
        "settled_meter",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("settlement_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("read", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["settlement_id"],
            ["settlement.id"],
            name=op.f("fk_settled_meter_settlement_id_settlement"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_settled_meter")),
        sa.UniqueConstraint(
            "settlement_id", "code", name=op.f("uq_settled_meter_settlement_id_code")
        ),
    )
    op.create_table(
        "settled_reading",
        sa.Column("settled_meter_id", sa.Integer(), nullable=False),
        sa.Column("hour", db.UtcDateTime(timezone=True), nullable=False),
        sa.Column("consumption_mwh", sa.Double(), nullable=False),
        sa.Column("generation_mwh", sa.Double(), nullable=False),
        sa.Column("settled_consumption_mwh", sa.Double(), nullable=False),
        sa.Column("settled_generation_mwh", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(
            ["settled_meter_id"],
            ["settled_meter.id"],
            name=op.f("fk_settled_reading_settled_meter_id_settled_meter"),
        ),
        sa.PrimaryKeyConstraint("settled_meter_id", "hour", name=op.f("pk_settled_reading")),
    )
    with op.batch_alter_table("meter", schema=None) as batch_op:
        batch_op.add_column(sa.Column("code", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("meter", schema=None) as batch_op:
        batch_op.drop_column("code")

    op.drop_table("settled_reading")
    op.drop_table("settled_meter")
    with op.batch_alter_table("settlement", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_settlement_organization_id"))

    op.drop_table("settlement")
