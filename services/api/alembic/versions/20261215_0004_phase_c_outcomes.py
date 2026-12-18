"""Phase C migration: anonymized case outcomes table for feedback into forecasts and risk mapping.

Revision ID: 20261215_0004
Revises: 20261215_0003
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261215_0004"
down_revision: str | None = "20261215_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "case_outcomes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, unique=True, index=True),
        sa.Column("hospital_id", sa.Uuid(), sa.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("district", sa.String(100), nullable=False, server_default="Bengaluru Urban", index=True),
        sa.Column("arrival_delay_minutes", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(32), nullable=False, server_default="recovered"),
        sa.Column("complications", sa.JSON(), nullable=False),
        sa.Column("asv_reaction", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("vials_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recorded_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("case_outcomes")
