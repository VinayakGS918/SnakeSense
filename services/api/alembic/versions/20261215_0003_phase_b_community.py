"""Phase B migration: verified snake rescuer directory and seasonal alert opt-in subscriptions.

Revision ID: 20261215_0003
Revises: 20261214_0002
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261215_0003"
down_revision: str | None = "20261214_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "verified_rescuers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("district", sa.String(100), nullable=False, index=True),
        sa.Column("state", sa.String(100), nullable=False, server_default="Karnataka"),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("organization", sa.String(160), nullable=False, server_default="Authorized Wildlife Volunteer"),
        sa.Column("authorization_id", sa.String(80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false(), index=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("verified_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "seasonal_alert_subscriptions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("phone", sa.String(32), nullable=False, unique=True, index=True),
        sa.Column("district", sa.String(100), nullable=False, index=True),
        sa.Column("cell_id", sa.String(64), nullable=True, index=True),
        sa.Column("preferred_language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("is_opted_in", sa.Boolean(), nullable=False, server_default=sa.true(), index=True),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("seasonal_alert_subscriptions")
    op.drop_table("verified_rescuers")
